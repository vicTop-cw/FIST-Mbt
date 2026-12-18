/// model_router.mbt —— 模型路由核心（合并自兄弟项目 fist-model-router v0.1.0）
///
/// 语义：免费优先 + 达阈值(默认 95%)自动切付费 + 付费耗尽切回免费 + 每模型独立 5h 滚动窗口。
///
/// 与源项目的三处**有意差异**（不是随手改，是本轮合并的裁决）：
///   1. 时钟不在这里注入：本文件的纯逻辑接受 `now` 字符串参数，由 `src/server` 用
///      `now_default()` 服务端盖章（对齐 BUG-33「不接受调用方注入 now」政策）。
///   2. 时间戳↔秒改用 civil-days 精确算法：源项目用「365 天固定年 + 每月 31 天」近似，
///      跨月/闰年会把窗口过期判定偏移到错误的时间（见 BUG-52）。
///   3. 空池不再越界取 `[0]`：源项目 `current_model()` 在池为空时索引 panic（BUG-53）。
///
/// 纯计算、零 IO、无绝对路径、无 API key——配额数字来自配置，绝不硬编码密钥。

///|
/// 模型档位：免费池 / 付费池
#derive(Eq, Debug)
pub enum ModelTier {
  Free
  Paid
}

///|
pub extend ModelTier with Eq::{not_equal, equal}

///|
pub extend ModelTier with @moonbitlang/core/debug.Debug::{to_repr}

///|
pub fn ModelTier::to_string(self : ModelTier) -> String {
  match self {
    Free => "free"
    Paid => "paid"
  }
}

///|
/// 未知字符串 → None（调用方必须显式处理，不得静默当免费档）
pub fn ModelTier::from_string(s : String) -> ModelTier? {
  match s.trim() {
    "free" => Some(Free)
    "paid" => Some(Paid)
    _ => None
  }
}

///|
/// 单模型配额追踪（limit<=0 表示无限配额）
///
/// `lane`：OFM 渠道维度元数据（P0.1，如 zen/kilo/eac）。空串 = 未标注渠道，
/// 语义是「未知」而不是「默认渠道」——调用方不得把空 lane 当成某个具体渠道路由。
#derive(Eq, Debug)
pub struct ModelQuota {
  name : String
  tier : ModelTier
  limit : Int32
  mut used : Int32
  mut window_start : String
  lane : String
  /// P1.3：单次调用价格（美元），0 = 未知/免费，不参与性价比比较
  price_per_call : Double
  /// P1.3：每 1k token 价格（美元），0 = 未知
  price_per_1k : Double
  /// P1.3：质量排名（数值越大越强），0 = 未知/不参与
  rank : Int32
  /// P1.1：冷却截止（ISO 8601），"" = 无冷却
  mut cooldown_until : String
}

///|
pub extend ModelQuota with Eq::{not_equal, equal}

///|
pub extend ModelQuota with @moonbitlang/core/debug.Debug::{to_repr}

///|
/// 构造入口。`lane` 必须走这里传入：字段非 `pub`，跨包不得直接构造/改字段。
pub fn ModelQuota::new(
  name~ : String,
  tier~ : ModelTier,
  limit~ : Int32 = 0,
  used~ : Int32 = 0,
  window_start~ : String = "",
  lane~ : String = "",
  price_per_call~ : Double = 0.0,
  price_per_1k~ : Double = 0.0,
  rank~ : Int32 = 0,
  cooldown_until~ : String = "",
) -> ModelQuota {
  // used/window_start 作为构造参数而非"建完再改"：跨包不得改 mut 字段（MoonBit 只允许
  // 定义包内改），状态恢复必须能在 src/server 里做，所以把入口做成构造函数。
  let u = if used < 0 { 0 } else { used }
  {
    name,
    tier,
    limit,
    used: u,
    window_start,
    lane: lane.trim().to_owned(),
    price_per_call,
    price_per_1k,
    rank,
    cooldown_until,
  }
}

///|
/// 剩余配额。无限配额返回 -1（而不是源项目的 999999 魔数——调用方无法区分"很多"与"无限"）
pub fn ModelQuota::remaining(self : ModelQuota) -> Int32 {
  if self.limit <= 0 {
    -1
  } else {
    let r = self.limit - self.used
    if r < 0 {
      0
    } else {
      r
    }
  }
}

///|
pub fn ModelQuota::usage_pct(self : ModelQuota) -> Double {
  if self.limit <= 0 {
    0.0
  } else {
    self.used.to_double() * 100.0 / self.limit.to_double()
  }
}

///|
pub fn ModelQuota::is_exhausted(self : ModelQuota) -> Bool {
  if self.limit <= 0 {
    false
  } else {
    self.used >= self.limit
  }
}

///|
/// P1.3：性价比评分 = rank / (price_per_call + price_per_1k + 1)。价格或排名未知（=0）返回 0.0，
/// 表示"不参与性价比比较"（保持原顺序）。分母 +1 避免免费模型（价格 0）除以零。
pub fn ModelQuota::cost_performance(self : ModelQuota) -> Double {
  if self.price_per_call <= 0.0 && self.price_per_1k <= 0.0 {
    return 0.0
  }
  if self.rank <= 0 {
    return 0.0
  }
  let denom = self.price_per_call + self.price_per_1k + 1.0
  self.rank.to_double() / denom
}

///|
/// P1.1：标记失败冷却。`cooldown_until_iso` = 冷却截止 ISO；"" 表示立即清除冷却。
/// 非 pub 字段的 mut 只能在定义包内改，故做成包内 pub 方法，跨包经此调用。
pub fn ModelQuota::mark_failure(
  self : ModelQuota,
  cooldown_until_iso : String,
) -> Unit {
  self.cooldown_until = cooldown_until_iso
}

///|
/// P1.1：是否在冷却期（now_iso 早于 cooldown_until）。cooldown_until 为空视为无冷却。
pub fn ModelQuota::in_cooldown(self : ModelQuota, now_iso : String) -> Bool {
  if self.cooldown_until == "" {
    return false
  }
  let now_secs = iso_to_secs(now_iso)
  let cool_secs = iso_to_secs(self.cooldown_until)
  // 冷却截止越出可表示域（T0r782 后=5 位年份，ISO 形状外）时 `iso_to_secs` 返回 -1：
  // 此时 `now_secs < cool_secs` 会因 `now < -1` 恒为 false，导致冷却形同虚设。
  // fail-open 放行（模型可被再次采用），让下一次 mark_failure 用合法时间戳自然重置冷却；
  // 比永久锁死可恢复。⇒ Int64 承载后 2038/2099 这类日期已是合法域内值，按真实时序判，
  // 不再走这条哨兵。
  if cool_secs <= 0 {
    return false
  }
  // BUG-584：上面那段意图（「比永久锁死可恢复」）此前**只落在 cool 臂**，now 臂没防——
  // `iso_to_secs(now_iso)` 的 -1 域外/非法哨兵让 `-1 < cool_secs` **恒真** ⇒ 模型被
  // **永久锁死**（`quota_admitted`/`pool_pick` 永久跳过，`mark_failure("")` 也解不开：
  // 锁死的是判定而不是数据）。**坏 now 串今天就能到达这一格**。同因同判：now 侧同样
  // fail-open，`<= 0` 与 cool 臂口径一致（epoch-0 那格也按哨兵处理——1970 墙钟不是
  // 本模块的正常输入，锁死比放行更糟）。
  if now_secs <= 0 {
    return false
  }
  now_secs < cool_secs
}

///|
pub fn ModelQuota::to_json(self : ModelQuota) -> Json {
  Json::object({
    "name": Json::string(self.name),
    "tier": Json::string(self.tier.to_string()),
    "used": Json::number(self.used.to_double()),
    "limit": Json::number(self.limit.to_double()),
    "remaining": Json::number(self.remaining().to_double()),
    "usage_pct": Json::number(self.usage_pct()),
    "exhausted": Json::boolean(self.is_exhausted()),
    "window_start": Json::string(self.window_start),
    "lane": Json::string(self.lane),
    "price_per_call": Json::number(self.price_per_call),
    "price_per_1k": Json::number(self.price_per_1k),
    "rank": Json::number(self.rank.to_double()),
    "cost_performance": Json::number(self.cost_performance()),
    "cooldown_until": Json::string(self.cooldown_until),
  })
}

///|
/// P1.3：按性价比降序排列一个池（原地）。性价比相同（含未知=0）保持原相对顺序（稳定排序）。
pub fn sort_by_cost_performance(pool : Array[ModelQuota]) -> Unit {
  let n = pool.length()
  // 简单稳定插入排序（池通常 4-8 个，无必要引入快排）
  let mut i = 1
  while i < n {
    let key = pool[i]
    let kcp = key.cost_performance()
    let mut j = i
    while j > 0 {
      let prev = pool[j - 1]
      if prev.cost_performance() < kcp {
        pool[j] = prev
        j = j - 1
      } else {
        break
      }
    }
    pool[j] = key
    i = i + 1
  }
}

///|
/// P1.1/P1.3：计算备用链——同档位按性价比排序，然后另一档位（同纪律），
/// 过滤 unhealthy、已耗尽。返回模型名字符串数组。
pub fn compute_fallback_chain(
  config : RouterConfig,
  primary : String,
  unhealthy_ids~ : Array[String] = [],
) -> Array[String] {
  let cur_tier = find_tier(config, primary)
  let first_pool = if cur_tier == Free {
    config.free_models
  } else {
    config.paid_models
  }
  let second_pool = if cur_tier == Free {
    config.paid_models
  } else {
    config.free_models
  }
  let ordered_first = sort_pool_copy(first_pool, unhealthy_ids~)
  let ordered_second = sort_pool_copy(second_pool, unhealthy_ids~)
  let mut chain : Array[String] = []
  for m in ordered_first {
    if m.name != primary &&
      !is_model_unhealthy(m.name, unhealthy_ids) &&
      !m.is_exhausted() {
      chain = chain + [m.name]
    }
  }
  for m in ordered_second {
    if !is_model_unhealthy(m.name, unhealthy_ids) && !m.is_exhausted() {
      chain = chain + [m.name]
    }
  }
  chain
}

///|
/// 找模型所在档位；找不到返回 Free（保守）
fn find_tier(config : RouterConfig, name : String) -> ModelTier {
  for m in config.free_models {
    if m.name == name {
      return Free
    }
  }
  for m in config.paid_models {
    if m.name == name {
      return Paid
    }
  }
  Free
}

///|
/// 按性价比排序后的副本（只取未耗尽且不在黑名单的模型）
fn sort_pool_copy(
  pool : Array[ModelQuota],
  unhealthy_ids~ : Array[String] = [],
) -> Array[ModelQuota] {
  let mut kept : Array[ModelQuota] = []
  for m in pool {
    if !is_model_unhealthy(m.name, unhealthy_ids) && !m.is_exhausted() {
      kept = kept + [m]
    }
  }
  sort_by_cost_performance(kept)
  kept
}

///|
/// 兵种池标签 → 档位提示（§8.3 路由联动；展示层标签的纯函数映射，不引入协议枚举）。
/// 特种兵/炮兵走付费池（重任务/高价值），其余兵种走免费池（轻任务/通用）。
/// 未知标签保守回退免费池（便宜优先，与默认策略一致，零回归）。
pub fn pool_label_tier_hint(label : String) -> String {
  let l = label.trim().to_lower()
  // 池标签形态（paid-premium / paid-flagship）与兵种名形态（特种兵 / 炮兵）都认；
  // §8.3 只把「重任务/高价值」两兵种导向付费池，其余一律免费池（便宜优先）。
  if l.contains("paid") || l.contains("特种") || l.contains("炮兵") {
    "paid"
  } else {
    "free"
  }
}

///|
/// 兵种/池标签 → 路由提示理由文案（供决策 reason 与面板「兵种分布」视图消费）。
/// 标签直接复用 display 层 `soldier_type_of` 的 8 兵种名；未识别走通用文案。
pub fn soldier_label_reason(label : String) -> String {
  match label {
    "特种兵" =>
      "特种兵：白名单专属最强模型（高价值/紧急/架构）"
    "炮兵" => "炮兵：付费旗舰池重任务（大重构/算法攻坚）"
    "侦查兵" =>
      "侦查兵：免费池便宜快速模型（情报搜集/调研）"
    "骑兵" => "骑兵：免费池低延迟中端模型（短平快/高频）"
    "通信兵" => "通信兵：免费池快速模型（消息/汇报/提醒）"
    "医疗兵" =>
      "医疗兵：免费池中端模型（错误修复/故障恢复）"
    "后勤兵" => "后勤兵：免费池通用模型（整理/分配/归档）"
    "工兵" => "工兵：免费池通用模型（环境/依赖/脚本）"
    _ => "通用：免费池通用模型（默认）"
  }
}

///|
/// 路由配置（窗口长度 / 切换阈值 / 两个模型池 / OFM 端点）
///
/// `ofm_endpoint`（P0.1）：dsh-our-free-model 外部服务的 OpenAI 兼容 base（如
/// `http://127.0.0.1:18899/v1`）。空串 = 未配置。
///
/// **本结构体刻意没有 API key 字段**：配置会被四态投影到 skill/插件目录，密钥一旦进结构体
/// 就会进投影。密钥只从进程环境变量读（`FIST_OFM_KEY`），由 `src/server` 层注入。
#derive(Eq, Debug)
pub struct RouterConfig {
  window_seconds : Int32
  threshold_pct : Double
  free_models : Array[ModelQuota]
  paid_models : Array[ModelQuota]
  ofm_endpoint : String
  // P2：laya 判断路由开关。默认 false（零回归）；开启后 pick 接受 laya_prefer_tier 软性提示。
  use_laya : Bool
  // P2c：CAF 记忆路由开关。默认 false（零回归）；开启后 pick 用 caf_soft_reorder 软性排序。
  use_caf_memory : Bool
  // P2c/P2d：CAF 冷启动偏好模型列表（有序）。默认空 = 零回归，`pick_caf` 走纯 `caf_soft_reorder`；
  // 非空时走 `caf_soft_reorder_with_preference`（记忆充足退化成功率排序、记忆不足按偏好冷启动）。
  caf_default_preference : Array[String]
  // P2d：视为「记忆充足」的最小证据数。默认 10；0 表示任何证据都算充足。
  caf_min_evidences : Int32
  // P4：agent_services 高优路由池——常驻 fist-agent 服务端点（免费、质量好）。
  // 非空时 pick 的**第一优先级软提示层**（先于 laya 档位提示）：从 free 池挑
  // "agent:" 前缀条目；配额硬约束一律不破，无容量回落正常逻辑（零回归）。
  agent_services : Array[String]
}

///|
pub extend RouterConfig with Eq::{not_equal, equal}

///|
pub extend RouterConfig with @moonbitlang/core/debug.Debug::{to_repr}

///|
/// 默认配置：与源项目 config/fist-model-router.json 同形的**样例默认值**（不含任何密钥）。
/// 真实部署请用 `model_router_config` 覆盖池与限额。
///
/// `ofm_endpoint` 默认**空串 = 未配置**：P0.1 只做结构扩展，不改变任何现有路由行为
/// （零回归）。真正启用 OFM 由部署侧给 env/config，绝不在代码里硬编码一个"看起来能用"
/// 的端点——那会让「没配 OFM」和「配了 OFM」在读数上无法区分。
///
/// `free_models` 已是**真实 OFM 模型 ID**（2026-10-12 实机 GET `{ofm_endpoint}/models` 拉到的
/// 8 个 `owned_by=our-free-model` 的 free 模型），替换掉原先的 AtomGit 样例；`lane="ofm"`
/// 是把「同属外部 OFM 通道」这一**已核实事实**标出来，不是从 id 猜 SenseNova 的 zen/kilo/eac。
pub fn RouterConfig::default() -> RouterConfig {
  let free = [
    ModelQuota::new(
      name="ling-3.1-flash-free",
      tier=Free,
      limit=100,
      lane="ofm",
    ),
    ModelQuota::new(
      name="mimo-v2.6-flash-free",
      tier=Free,
      limit=100,
      lane="ofm",
    ),
    ModelQuota::new(
      name="muse-spark-1.2-contributor-free",
      tier=Free,
      limit=100,
      lane="ofm",
    ),
    ModelQuota::new(
      name="muse-spark-1.3-contributor-free",
      tier=Free,
      limit=100,
      lane="ofm",
    ),
    ModelQuota::new(
      name="nemotron-3.5-lightning-free",
      tier=Free,
      limit=100,
      lane="ofm",
    ),
    ModelQuota::new(
      name="step-5-preview-free",
      tier=Free,
      limit=100,
      lane="ofm",
    ),
    ModelQuota::new(
      name="longcat-2.5-preview-free",
      tier=Free,
      limit=100,
      lane="ofm",
    ),
    ModelQuota::new(name="space-bunny-free", tier=Free, limit=100, lane="ofm"),
  ]
  let paid = [
    ModelQuota::new(name="longcat/LongCat-2.0", tier=Paid, limit=50),
    ModelQuota::new(name="deepseek/deepseek-v4-pro", tier=Paid, limit=50),
    ModelQuota::new(name="Kimi/kimi-k3", tier=Paid, limit=50),
    ModelQuota::new(name="Doubao/doubao-seed-2-1-pro", tier=Paid, limit=50),
  ]
  {
    window_seconds: 18000,
    threshold_pct: 95.0,
    free_models: free,
    paid_models: paid,
    ofm_endpoint: "",
    use_laya: false,
    use_caf_memory: false,
    caf_default_preference: [],
    caf_min_evidences: 10,
    agent_services: [],
  }
}

///|
/// 路由决策结果
#derive(Eq, Debug)
pub struct RouteDecision {
  model_name : String
  tier : ModelTier
  reason : String
  switched : Bool
  next_switch_at : String
  available : Bool
  /// P1.1：备用链——主选失败时的有序候选模型名
  fallback_chain : Array[String]
  /// P2：laya 参与时标注 `laya:<tier>`（如 laya:paid），未参与 = 空串
  laya_reason : String
}

///|
pub extend RouteDecision with Eq::{not_equal, equal}

///|
pub extend RouteDecision with @moonbitlang/core/debug.Debug::{to_repr}

///|
pub fn RouteDecision::to_json(self : RouteDecision) -> Json {
  Json::object({
    "model": Json::string(self.model_name),
    "tier": Json::string(self.tier.to_string()),
    "reason": Json::string(self.reason),
    "switched": Json::boolean(self.switched),
    "available": Json::boolean(self.available),
    "next_switch_at": Json::string(self.next_switch_at),
    "fallback_chain": Json::array(
      self.fallback_chain.map(fn(x) { Json::string(x) }),
    ),
    "laya_reason": Json::string(self.laya_reason),
  })
}

// ---------------------------------------------------------------------------
// 时间戳：ISO8601(UTC) ↔ epoch 秒，civil-days 精确算法（无内置时钟，纯函数）
// ---------------------------------------------------------------------------

///|
/// 从 civil 日期到 epoch 天的精确换算（Howard Hinnant days_from_civil）
fn days_from_civil(y : Int32, m : Int32, d : Int32) -> Int32 {
  let yy = if m <= 2 { y - 1 } else { y }
  let era = (if yy >= 0 { yy } else { yy - 399 }) / 400
  let yoe = yy - era * 400
  let mp = (m + 9) % 12
  let doy = (153 * mp + 2) / 5 + d - 1
  let doe = yoe * 365 + yoe / 4 - yoe / 100 + doy
  era * 146097 + doe - 719468
}

///|
/// epoch 天到 civil 日期（inverse；Int64 —— T0r782 取消 Int32 承载）
fn civil_from_days_i64(z : Int64) -> (Int64, Int64, Int64) {
  let z2 = z + 719468L
  let era = (if z2 >= 0L { z2 } else { z2 - 146096L }) / 146097L
  let doe = z2 - era * 146097L
  let yoe = (doe - doe / 1460L + doe / 36524L - doe / 146096L) / 365L
  let yy = yoe + era * 400L
  let doy = doe - (365L * yoe + yoe / 4L - yoe / 100L)
  let mp = (5L * doy + 2L) / 153L
  let d = doy - (153L * mp + 2L) / 5L + 1L
  let m = if mp < 10L { mp + 3L } else { mp - 9L }
  let y = if m <= 2L { yy + 1L } else { yy }
  (y, m, d)
}

///|
fn two(v : Int64) -> String {
  let d1 = v / 10
  let d2 = v % 10
  "\{d1}\{d2}"
}

///|
/// R130：`iso_to_secs` 原只挡 `d > 31`，`2024-02-30` 会被 Hinnant 算法归一成
/// `2024-03-01`（与后者同值），`2024-04-31` 同样静默入值。按真实日历挡。
fn is_leap_year(y : Int32) -> Bool {
  (y % 4 == 0 && y % 100 != 0) || y % 400 == 0
}

///|
fn days_in_month(y : Int32, m : Int32) -> Int32 {
  if m == 2 {
    if is_leap_year(y) {
      29
    } else {
      28
    }
  } else if m == 4 || m == 6 || m == 9 || m == 11 {
    30
  } else {
    31
  }
}

///|
/// ISO8601 → epoch 秒（Int64）；非法/越界/缺位一律返回 -1（调用方必须显式处理，不得当作 0 秒）。
///
/// T0r782 / BUG-584 残余：epoch 秒统一以 Int64 承载 ⇒ **取消 2037 上界**（旧实现为
/// `days*86400` 不越过 Int32 才把年界压在 2037，导致墙钟越过该域后窗口永不 expired、
/// 用量只增不减的「窗口冻结」）。现在年界只剩 4 位定点的自然上限 9999。
pub fn iso_to_secs(s : String) -> Int64 {
  let cs = s.to_array()
  // 最少 "YYYY-MM-DDThh:mm:ss" = 19 个字符
  if cs.length() < 19 {
    return -1L
  }
  let mut dig : Array[Int32] = []
  for c in cs {
    let o = c.to_int() - 48
    let v = if o >= 0 && o <= 9 { o } else { -1 }
    dig = dig + [v]
  }
  let digit_idx = [0, 1, 2, 3, 5, 6, 8, 9, 11, 12, 14, 15, 17, 18]
  let mut bad_digit = false
  for k in digit_idx {
    if dig[k] < 0 {
      bad_digit = true
    }
  }
  if bad_digit {
    return -1L
  }
  // 分隔符必须"非数字"，且形状必须是 - - T : : （用显式 String 绑定，避免 StringView/String 混比）
  let dash : Char = '-'
  let colon : Char = ':'
  let t_up : Char = 'T'
  let t_lo : Char = 't'
  let sep_ok = cs[4] == dash &&
    cs[7] == dash &&
    (cs[10] == t_up || cs[10] == t_lo) &&
    cs[13] == colon &&
    cs[16] == colon
  if !sep_ok {
    return -1L
  }
  let y = dig[0] * 1000 + dig[1] * 100 + dig[2] * 10 + dig[3]
  let mo = dig[5] * 10 + dig[6]
  let d = dig[8] * 10 + dig[9]
  let h = dig[11] * 10 + dig[12]
  let mi = dig[14] * 10 + dig[15]
  let sec = dig[17] * 10 + dig[18]
  // T0r782：Int64 承载后取消 2037 上界（旧界是 BUG-218 为防 `days*86400` 越过 Int32
  // 而设，越界会让「墙钟已过域、窗口永不 expired」）。年份是 4 位定点，自然上限 9999。
  if y < 1970 ||
    y > 9999 ||
    mo < 1 ||
    mo > 12 ||
    d < 1 ||
    d > days_in_month(y, mo) {
    return -1L
  }
  if h > 23 || mi > 59 || sec > 60 {
    return -1L
  }
  days_from_civil(y, mo, d).to_int64() * 86400L +
  h.to_int64() * 3600L +
  mi.to_int64() * 60L +
  sec.to_int64()
}

///|
/// epoch 秒 → ISO8601(UTC)；负秒或年份超出 9999 返回 ""
pub fn secs_to_iso(secs : Int64) -> String {
  if secs < 0 {
    return ""
  }
  let days = secs / 86400L
  let rem = secs % 86400L
  let (y, m, d) = civil_from_days_i64(days)
  if y < 1970 || y > 9999 {
    return ""
  }
  let h = rem / 3600
  let mi = rem % 3600 / 60
  let s = rem % 60
  let y4 = if y < 1000L { "0" + y.to_string() } else { y.to_string() }
  "\{y4}-\{two(m)}-\{two(d)}T\{two(h)}:\{two(mi)}:\{two(s)}Z"
}

// ---------------------------------------------------------------------------
// BUG-584/585/586 同族的**可表示域**基元（时间戳加法的唯一算式口径）
//
// T0r782：`iso_to_secs` 已改 Int64 承载，声明域是 1970..9999（旧 2037/2091 顶已消除；
// 5 位年份越界一律 -1 哨兵）。所有「时间戳 + 秒数」的算式仍须先对着这个域做判据，再落地成
// ISO —— 否则越过 4 位年份或遇到非法串 ⇒ `secs_to_iso` 产出 "" ⇒ 冷却被**静默清除**
//（BUG-585），或写出读不回来的假日期（BUG-586）。
// ---------------------------------------------------------------------------

///|
/// `iso_to_secs ∘ secs_to_iso` 往返成立的**最大 epoch 秒**（可表示域上界）。
///
/// 刻意**不写死年份/秒数常数**：上界是 `iso_to_secs` 自己定的（T0r782 后为 4 位年份
/// 9999），这里按「往返成立」这一**定义**反解——谓词对 s 单调（域内往返成立是前缀，越界一律假），
/// 故二分有效。将来把边界放宽时这里自动跟着走，
/// 不留第二份需要人肉同步的口径（判例：同一规则多份实现 = 下一颗漂移雷）。
/// `2147483647` 是 **Int32 类型**的机器上界，不是域上界，故不作为「年份常数」看待。
/// T0r782：域上界改为 Int64 搜索空间（上限 9999 由 `iso_to_secs` 的年份校验定义）。
pub fn iso_domain_upper_secs() -> Int64 {
  let roundtrip_ok = fn(s : Int64) -> Bool { iso_to_secs(secs_to_iso(s)) == s }
  // 不变式：roundtrip_ok(lo) == true、roundtrip_ok(hi) == false
  let mut lo = 0L
  let mut hi : Int64 = 9223372036854775807L
  if !roundtrip_ok(lo) || roundtrip_ok(hi) || hi - lo < 1L {
    // 谓词不再单调 = iso_to_secs/secs_to_iso 的边界被改坏；宁可回 0（调用方的域校验
    // 会因此拒绝一切非零秒数 = 显式失败），也不冒「上界算大 ⇒ 绕回又回来了」的险。
    return 0L
  }
  while hi - lo > 1L {
    let mid = lo + (hi - lo) / 2L
    if roundtrip_ok(mid) {
      lo = mid
    } else {
      hi = mid
    }
  }
  lo
}

///|
/// BUG-586：滚动窗口**截止时刻**（`next_switch_at` 展示字段）的唯一算式。
/// 修前三处各写一遍 `secs_to_iso(iso_to_secs(now) + window_seconds)`，大 `window_seconds`
/// 走 Int32 绕回（`num_to_int_safe` 钳到 ±2e9 且只拒非正，够得到绕回档）。
///
/// 口径：
/// - `now` 非法/域外 ⇒ ""（「无法盖章」——修前这里会写出 1970 的假截止时刻）。
/// - `now + window_seconds` 超出可表示域 ⇒ **饱和到域上界**（看得见「远在声明域之外」，
///   既不是空串也不是 `iso_to_secs` 读不回的 2038 假日期）。
/// - 其余逐字与旧算式一致（合法窗口零回归，含 `window_seconds < 0` 这一不可达档）。
/// 域校验用**减法**形式（`secs > bound - s`）而不是先把和算出来：和本身就是要防的绕回点。
pub fn window_deadline_iso(now : String, window_seconds : Int32) -> String {
  let s = iso_to_secs(now)
  if s < 0 {
    return ""
  }
  let bound = iso_domain_upper_secs()
  let w = window_seconds.to_int64()
  if w > bound - s {
    secs_to_iso(bound)
  } else {
    secs_to_iso(s + w)
  }
}

///|
// ---------------------------------------------------------------------------
// 5h 滚动窗口门（A1' 单一真源）
//
// 这里**没有** `@rx.rate_limit` / `@rx.throttle`。不是没查，是查完发现 API 表达不了；
// 逐条证据锁在 `rx_rate_limit_wbtest.mbt`（rx_1/rx_2），真源读数摘录：
//   * RX-MBT 的 `throttle/rate_limit` 语义 = 「每 ms 毫秒最多放行 **1** 个值，窗口内多余的
//     值**静默丢弃**」（.mooncakes/vicTop-cw/RX-MBT/rx/ops_time.mbt:288-352）——它表达不了
//     「每模型窗口内 N 次配额」（本模块 limit=100/50），也没有「读回剩余配额」的 API；
//     而 used/remaining/usage_pct/exhausted 是准入判定与 model_router_status 的公开读数。
//   * 它的 `Clock` 是**虚拟时钟**：从 0 起、只能 `advance` 推进、没有墙钟源
//     （ops_time.mbt:20-41）；本模块的时间戳由服务端盖章（BUG-33 政策），换不上。
//
// 所以窗口记账仍是确定性的手搓计数，但**收敛到下面这几个函数**——窗口到期判定、
// 起点写入、配额消费、准入判定从此各只有一处实现（原来是 window_reset_check /
// record_call / pool_pick / pick_with_* 五处各写一遍）。`now` 是本门的**唯一时钟注入点**：
// 将来 B1 若把 RX `Clock` 落到引擎侧，只需换 `now` 的来源，记账逻辑不用改。
// ---------------------------------------------------------------------------

///|
/// 窗口已流逝秒数；任一端 ISO 非法 → -1（调用方必须显式处理，不得当成 0 秒）
pub fn window_elapsed_secs(window_start : String, now : String) -> Int64 {
  let s = iso_to_secs(window_start)
  if s < 0 {
    return -1L
  }
  let n = iso_to_secs(now)
  if n < 0 {
    return -1L
  }
  n - s
}

///|
/// 窗口是否到期：恰满 `window_seconds` 即算到期（`>=` 边界语义，与 rt_6 锁一致）。
/// 起点为空/任一时间戳非法一律 false（不重置），绝不用坏时间戳清零用量。
pub fn window_expired(
  window_start : String,
  now : String,
  window_seconds : Int32,
) -> Bool {
  let elapsed = window_elapsed_secs(window_start, now)
  // BUG-584 同形检查（结论：**这一侧刻意与 in_cooldown 反方向**，维持 fail-closed）。
  // `elapsed` 为负有三种成因——① window_start 非法/域外、② now 非法/域外（两者都是
  // `window_elapsed_secs` 的 -1 哨兵）、③ 两端合法但时钟倒挂。三者一律「不过期」，
  // 且必须是**显式**一行而不是靠 `-1 >= 0` 这个算术巧合：过期分支会把 `used` 清零并把
  // `window_start` 改写成这个坏 now，即「用坏时钟清零用量」（R231 已锁：'量不出来'不能当
  // '该重置'；上游 `window_reset_check` 的 `now_s < 0 ⇒ 0 次重置` 是同一条方向）。
  // 残余后果如实记账、不在此门里偷偷绕过：时钟越过可表示域（T0r782 后=5 位年份）⇒ 窗口永不
  // expired ⇒ 用量只增不减 ⇒ 最终 available=false；这是「量不出来不重置」的既定方向，
  // 不是把坏时间戳当成一次重置。
  if elapsed < 0 {
    return false
  }
  elapsed >= window_seconds.to_int64()
}

///|
/// 打开窗口：`window_start` 为空时记为 `now`；非空则**不动**。
/// 起点只由「首次使用」或「过期重置」写——每次调用都往后推会让窗口永不过期。
pub fn quota_window_open(m : ModelQuota, now : String) -> Unit {
  if m.window_start == "" {
    m.window_start = now
  }
}

///|
/// 到期则重置（used=0、window_start=now）；返回本次是否真的重置了一个窗口。
pub fn quota_window_reset_if_expired(
  m : ModelQuota,
  now : String,
  window_seconds : Int32,
) -> Bool {
  if m.window_start != "" && window_expired(m.window_start, now, window_seconds) {
    m.used = 0
    m.window_start = now
    true
  } else {
    false
  }
}

///|
/// 记一次真实调用——窗口记账的**唯一 choke point**：先按到期重置，再初始化起点，最后 used+1。
pub fn quota_window_consume(
  m : ModelQuota,
  now : String,
  window_seconds : Int32,
) -> Unit {
  let _ = quota_window_reset_if_expired(m, now, window_seconds)
  quota_window_open(m, now)
  m.used = m.used + 1
}

///|
/// 准入判定（四条硬约束的单一真源）：未达阈值 && 未耗尽 && 不在冷却 && 不在黑名单。
/// 短路顺序与原 `pool_pick` 一致；阈值是**严格小于**（95% 已算达阈值）。
pub fn quota_admitted(
  m : ModelQuota,
  threshold : Double,
  now : String,
  unhealthy_ids : Array[String],
) -> Bool {
  m.usage_pct() < threshold &&
  !m.is_exhausted() &&
  !m.in_cooldown(now) &&
  !is_model_unhealthy(m.name, unhealthy_ids)
}

///|
/// 池内第一个可用模型下标（环形扫描：未达阈值且未耗尽且**不在黑名单**）；空池/全不可用 → None
fn pool_pick(
  pool : Array[ModelQuota],
  start_idx : Int32,
  threshold : Double,
  now~ : String,
  unhealthy_ids~ : Array[String] = [],
) -> Int32? {
  let n = pool.length()
  if n == 0 {
    return None
  }
  let mut i = 0
  while i < n {
    // BUG-73：下标必须随 i 走（(start_idx + i)），旧式 `(start_idx % n + n) % n` 把同一个
    // 格子重测 n 次 —— 游标停在耗尽模型上时整档被判不可用，于是"免费池还有健康模型"
    // 却切到付费档（白花钱 + switch_count 假增长）。负数绕回仍要保留（% 与被除数同号）。
    let idx = ((start_idx + i) % n + n) % n
    if quota_admitted(pool[idx], threshold, now, unhealthy_ids) {
      return Some(idx)
    }
    i = i + 1
  }
  None
}

///|
/// 模型路由器（档位状态机 + 池内轮询游标）
#derive(Eq, Debug)
pub struct ModelRouter {
  config : RouterConfig
  mut free_idx : Int32
  mut paid_idx : Int32
  mut current_tier : ModelTier
  mut switch_count : Int32
  mut last_switch_at : String
  mut last_reason : String
  // 本次真正选中/使用的模型名（BUG-56：游标 free_idx/paid_idx 指向的是**下一个**候选，
  // 不能拿它当"当前模型"报给调用方，否则同一响应里 decision.model 与 usage.current_model 自相矛盾）
  mut last_pick : String
}

///|
pub extend ModelRouter with Eq::{not_equal, equal}

///|
pub extend ModelRouter with @moonbitlang/core/debug.Debug::{to_repr}

///|
pub fn ModelRouter::from_config(config : RouterConfig) -> ModelRouter {
  {
    config,
    free_idx: 0,
    paid_idx: 0,
    current_tier: Free,
    switch_count: 0,
    last_switch_at: "",
    last_reason: "",
    last_pick: "",
  }
}

///|
/// P1.1：标记某模型进入冷却。`cooldown_until_iso` = 冷却截止（ISO），"" 表示清除冷却。
pub fn ModelRouter::mark_failure(
  self : ModelRouter,
  model_name : String,
  cooldown_until_iso : String,
) -> Bool {
  let mut found = false
  for pool in [self.config.free_models, self.config.paid_models] {
    for m in pool {
      if m.name == model_name {
        m.mark_failure(cooldown_until_iso)
        found = true
      }
    }
  }
  found
}

///|
pub fn ModelRouter::new() -> ModelRouter {
  ModelRouter::from_config(RouterConfig::default())
}

///|
/// 当前档位的池（空池返回空数组，不 panic）
pub fn ModelRouter::active_pool(self : ModelRouter) -> Array[ModelQuota] {
  match self.current_tier {
    Free => self.config.free_models
    Paid => self.config.paid_models
  }
}

///|
/// 当前活跃模型；池为空 → None（源项目在此处越界索引 ⇒ panic）
pub fn ModelRouter::current_model(self : ModelRouter) -> ModelQuota? {
  let pool = self.active_pool()
  let idx = match self.current_tier {
    Free => self.free_idx
    Paid => self.paid_idx
  }
  if pool.length() == 0 {
    None
  } else {
    Some(pool[(idx % pool.length() + pool.length()) % pool.length()])
  }
}

///|
/// 每模型独立窗口过期重置；返回被重置的模型数
pub fn ModelRouter::window_reset_check(
  self : ModelRouter,
  now~ : String,
) -> Int32 {
  let now_s = iso_to_secs(now)
  if now_s < 0 {
    return 0
  }
  let win = self.config.window_seconds
  let pools = [self.config.free_models, self.config.paid_models]
  let mut reset = 0
  for pool in pools {
    let mut i = 0
    while i < pool.length() {
      if quota_window_reset_if_expired(pool[i], now, win) {
        reset = reset + 1
      }
      i = i + 1
    }
  }
  reset
}

///|
/// 选型（只决策不消耗配额）。全部不可用 → available=false 的决策，绝不静默返回空名。
/// 这里是 last_pick 的**唯一登记点**（BUG-56）：所有成功分支都归一到这一个 choke point，
/// 免得每条分支各写一遍、漏一条就又是一个"报告与实际不一致"的缺陷。
pub fn ModelRouter::pick(
  self : ModelRouter,
  now~ : String,
  unhealthy_ids~ : Array[String] = [],
  laya_prefer_tier~ : String = "",
  soldier_label~ : String = "",
) -> RouteDecision {
  let d = self.pick_inner(
    now~,
    unhealthy_ids~,
    laya_prefer_tier~,
    soldier_label~,
  )
  // P1.1：备用链在 pick 统一登记（单一 choke point，避免各分支重复计算）
  let d2 = if d.available && !d.model_name.is_empty() {
    {
      model_name: d.model_name,
      tier: d.tier,
      reason: d.reason,
      switched: d.switched,
      next_switch_at: d.next_switch_at,
      available: d.available,
      fallback_chain: compute_fallback_chain(
        self.config,
        d.model_name,
        unhealthy_ids~,
      ),
      laya_reason: d.laya_reason,
    }
  } else {
    d
  }
  if d2.available && !d2.model_name.is_empty() {
    self.last_pick = d2.model_name
  }
  d2
}

///|
/// 软性档位提示的统一实现（§8.3 把 laya 提示与兵种提示收敛到同一路径，避免两套复制）。
/// 先试提示档位池：有容量则按它 pick 并登记切换；无容量返回 None 让调用方回落正常逻辑。
/// 配额硬约束（usage_pct < threshold、未耗尽、不在冷却、不在黑名单）一律由 `pool_pick` 强制，
/// 软性提示不破任何硬约束。返回 None 时不改动 current_tier / 游标 / window_start。
fn ModelRouter::pick_with_hint(
  self : ModelRouter,
  tier : ModelTier,
  now~ : String,
  unhealthy_ids~ : Array[String],
  reason : String,
  laya_reason : String,
) -> RouteDecision? {
  let th = self.config.threshold_pct
  let pool = if tier == Free {
    self.config.free_models
  } else {
    self.config.paid_models
  }
  let idx0 = if tier == Free { self.free_idx } else { self.paid_idx }
  let nxt = window_deadline_iso(now, self.config.window_seconds)
  match pool_pick(pool, idx0, th, now~, unhealthy_ids~) {
    None => None
    Some(idx) => {
      let was_switch = self.current_tier != tier
      if was_switch {
        self.switch_count = self.switch_count + 1
        self.last_switch_at = now
      }
      self.current_tier = tier
      if tier == Free {
        self.free_idx = (idx + 1) % pool.length()
      } else {
        self.paid_idx = (idx + 1) % pool.length()
      }
      quota_window_open(pool[idx], now)
      Some({
        model_name: pool[idx].name,
        tier,
        reason,
        switched: was_switch,
        next_switch_at: nxt,
        available: true,
        laya_reason,
        fallback_chain: compute_fallback_chain(
          self.config,
          pool[idx].name,
          unhealthy_ids~,
        ),
      })
    }
  }
}

///|
fn ModelRouter::pick_inner(
  self : ModelRouter,
  now~ : String,
  unhealthy_ids~ : Array[String] = [],
  laya_prefer_tier~ : String = "",
  soldier_label~ : String = "",
) -> RouteDecision {
  let _ = self.window_reset_check(now~)
  let th = self.config.threshold_pct
  let free = self.config.free_models
  let paid = self.config.paid_models
  let nxt = window_deadline_iso(now, self.config.window_seconds)
  // P4：agent_services 第一优先级软提示层——常驻 fist-agent 服务（免费高优）。
  // 从 free 池挑 "agent:" 前缀条目（from_json 已注入）；配额硬约束由 pool_pick
  // 强制，agent 池无容量回落正常逻辑（零回归）。游标不动：agent 条目近乎不耗尽，
  // 恒取首个准入项即可。
  if self.config.agent_services.length() > 0 {
    let agent_pool = free.filter(fn(q) { q.name.has_prefix("agent:") })
    if agent_pool.length() > 0 {
      match pool_pick(agent_pool, 0, th, now~, unhealthy_ids~) {
        Some(idx) => {
          let was_switch = self.current_tier != Free
          if was_switch {
            self.switch_count = self.switch_count + 1
            self.last_switch_at = now
          }
          self.current_tier = Free
          quota_window_open(agent_pool[idx], now)
          return {
            model_name: agent_pool[idx].name,
            tier: Free,
            reason: "agent_service preferred (free high-priority)",
            switched: was_switch,
            next_switch_at: nxt,
            available: true,
            laya_reason: "agent_service:" + agent_pool[idx].name,
            fallback_chain: compute_fallback_chain(
              self.config,
              agent_pool[idx].name,
              unhealthy_ids~,
            ),
          }
        }
        None => () // agent 池无容量 → 回落正常逻辑
      }
    }
  }
  // P2：laya 软性档位提示——先试提示档位，配额硬约束仍在，不破。
  // 档位字符串大小写归一（laya sidecar 可能返回 "Free"/"Paid"，from_string 只收小写）。
  if laya_prefer_tier != "" {
    let hint_norm = match laya_prefer_tier.trim().to_owned() {
      "Free" | "FREE" => "free"
      "Paid" | "PAID" => "paid"
      other => other
    }
    match ModelTier::from_string(hint_norm) {
      None => ()
      Some(t) =>
        match
          self.pick_with_hint(
            t,
            now~,
            unhealthy_ids~,
            "laya prefer \{t.to_string()} tier",
            "laya:" + t.to_string(),
          ) {
          None => () // 提示档位无容量 → 回落正常逻辑
          Some(d) => return d
        }
    }
  }
  // §8.3 路由联动：兵种/池标签软性档位提示（配额硬约束仍在，与 laya 提示同一路径）。
  // 兵种只是展示层标签，此处仅消费池标签字符串，不引入协议枚举。
  if soldier_label != "" {
    let hint_tier = pool_label_tier_hint(soldier_label)
    match ModelTier::from_string(hint_tier) {
      None => ()
      Some(t) =>
        match
          self.pick_with_hint(
            t,
            now~,
            unhealthy_ids~,
            "soldier \{soldier_label} prefer \{t.to_string()} tier",
            "soldier:" + soldier_label,
          ) {
          None => () // 提示档位无容量 → 回落正常逻辑
          Some(d) => return d
        }
    }
  }
  match self.current_tier {
    Free =>
      match pool_pick(free, self.free_idx, th, now~, unhealthy_ids~) {
        Some(idx) => {
          self.free_idx = (idx + 1) % free.length()
          quota_window_open(free[idx], now)
          {
            model_name: free[idx].name,
            tier: Free,
            reason: "free tier has capacity",
            switched: false,
            next_switch_at: nxt,
            available: true,
            laya_reason: "",
            fallback_chain: [],
          }
        }
        None =>
          match pool_pick(paid, self.paid_idx, th, now~, unhealthy_ids~) {
            Some(idx) => {
              self.current_tier = Paid
              self.switch_count = self.switch_count + 1
              self.last_switch_at = now
              self.last_reason = "free tier reached \{th}% threshold"
              self.paid_idx = (idx + 1) % paid.length()
              quota_window_open(paid[idx], now)
              {
                model_name: paid[idx].name,
                tier: Paid,
                reason: self.last_reason,
                switched: true,
                next_switch_at: nxt,
                available: true,
                laya_reason: "",
                fallback_chain: [],
              }
            }
            None => {
              self.last_reason = "no available model: both pools exhausted or unconfigured"
              {
                model_name: "",
                tier: self.current_tier,
                reason: self.last_reason,
                switched: false,
                next_switch_at: "",
                available: false,
                laya_reason: "",
                fallback_chain: [],
              }
            }
          }
      }
    Paid =>
      match pool_pick(paid, self.paid_idx, th, now~, unhealthy_ids~) {
        Some(idx) => {
          self.paid_idx = (idx + 1) % paid.length()
          quota_window_open(paid[idx], now)
          {
            model_name: paid[idx].name,
            tier: Paid,
            reason: "paid tier has capacity",
            switched: false,
            next_switch_at: nxt,
            available: true,
            laya_reason: "",
            fallback_chain: [],
          }
        }
        None =>
          match pool_pick(free, self.free_idx, th, now~, unhealthy_ids~) {
            Some(idx) => {
              self.current_tier = Free
              self.switch_count = self.switch_count + 1
              self.last_switch_at = now
              self.last_reason = "paid pool exhausted, fallback to free"
              self.free_idx = (idx + 1) % free.length()
              quota_window_open(free[idx], now)
              {
                model_name: free[idx].name,
                tier: Free,
                reason: self.last_reason,
                switched: true,
                next_switch_at: nxt,
                available: true,
                laya_reason: "",
                fallback_chain: [],
              }
            }
            None => {
              self.last_reason = "no available model: both pools exhausted or unconfigured"
              {
                model_name: "",
                tier: self.current_tier,
                reason: self.last_reason,
                switched: false,
                next_switch_at: "",
                available: false,
                laya_reason: "",
                fallback_chain: [],
              }
            }
          }
      }
  }
}

///|
/// 记录一次真实调用（消耗配额）并返回当前决策
pub fn ModelRouter::record_call(
  self : ModelRouter,
  model~ : String,
  now~ : String,
) -> RouteDecision {
  let _ = self.window_reset_check(now~)
  let pools = [self.config.free_models, self.config.paid_models]
  let mut hit = false
  for pool in pools {
    let mut i = 0
    while i < pool.length() {
      if pool[i].name == model {
        quota_window_consume(pool[i], now, self.config.window_seconds)
        hit = true
      }
      i = i + 1
    }
  }
  let d = self.pick(now~)
  if hit {
    d
  } else {
    {
      model_name: d.model_name,
      tier: d.tier,
      reason: "unknown model '\{model}'（未在任何池中配置，用量未计入）",
      switched: d.switched,
      next_switch_at: d.next_switch_at,
      available: d.available,
      fallback_chain: d.fallback_chain,
      laya_reason: d.laya_reason,
    }
  }
}

///|
/// 手动切档（运维出口）。目标档位无可用模型时不切换，返回 available=false 并说明原因。
pub fn ModelRouter::force_switch(
  self : ModelRouter,
  tier~ : ModelTier,
  now~ : String,
) -> RouteDecision {
  let th = self.config.threshold_pct
  let pool = if tier == Free {
    self.config.free_models
  } else {
    self.config.paid_models
  }
  match pool_pick(pool, 0, th, now~) {
    None => {
      self.last_reason = "target tier \{tier.to_string()} 无可用模型，保持原档位"
      {
        model_name: "",
        tier: self.current_tier,
        reason: self.last_reason,
        switched: false,
        next_switch_at: "",
        available: false,
        laya_reason: "",
        fallback_chain: [],
      }
    }
    Some(idx) => {
      // 已在目标档位 ⇒ 显式 no-op（不许把"没切"报成"切了"）
      let noop = self.current_tier == tier
      if !noop {
        self.switch_count = self.switch_count + 1
        self.last_switch_at = now
        self.last_reason = "manual switch"
      }
      self.current_tier = tier
      if tier == Free {
        self.free_idx = (idx + 1) % pool.length()
      } else {
        self.paid_idx = (idx + 1) % pool.length()
      }
      pool[idx].window_start = now
      self.last_pick = pool[idx].name
      {
        model_name: pool[idx].name,
        tier,
        reason: if noop {
          "already on target tier"
        } else {
          "manual switch"
        },
        switched: !noop,
        next_switch_at: window_deadline_iso(now, self.config.window_seconds),
        available: true,
        fallback_chain: compute_fallback_chain(self.config, pool[idx].name),
        laya_reason: "",
      }
    }
  }
}

///|
/// 用量报告（每模型 used/limit/占比/是否超阈值 + 合计）
pub fn ModelRouter::usage_report(self : ModelRouter) -> Json {
  let mut total_used = 0
  for m in self.config.free_models {
    total_used = total_used + m.used
  }
  for m in self.config.paid_models {
    total_used = total_used + m.used
  }
  let with_share = fn(m : ModelQuota) -> Json {
    let share = if total_used <= 0 {
      0.0
    } else {
      m.used.to_double() * 100.0 / total_used.to_double()
    }
    Json::object({
      "name": Json::string(m.name),
      "tier": Json::string(m.tier.to_string()),
      "used": Json::number(m.used.to_double()),
      "limit": Json::number(m.limit.to_double()),
      "remaining": Json::number(m.remaining().to_double()),
      "usage_pct": Json::number(m.usage_pct()),
      "share_pct": Json::number(share),
      "over_threshold": Json::boolean(
        m.usage_pct() >= self.config.threshold_pct,
      ),
      "exhausted": Json::boolean(m.is_exhausted()),
      "window_start": Json::string(m.window_start),
      "cooldown_until": Json::string(m.cooldown_until),
    })
  }
  let cur = self.current_model()
  let cursor_name = match cur {
    Some(m) => m.name
    None => ""
  }
  // BUG-56：current_model 报"真在用哪个"（最近一次选中），游标位另起名 cursor_model
  let in_use = if self.last_pick.is_empty() {
    cursor_name
  } else {
    self.last_pick
  }
  Json::object({
    "window_seconds": Json::number(self.config.window_seconds.to_double()),
    "window_hours": Json::number(
      self.config.window_seconds.to_double() / 3600.0,
    ),
    "threshold_pct": Json::number(self.config.threshold_pct),
    "current_tier": Json::string(self.current_tier.to_string()),
    "current_model": Json::string(in_use),
    "cursor_model": Json::string(cursor_name),
    "last_pick": Json::string(self.last_pick),
    "switch_count": Json::number(self.switch_count.to_double()),
    "last_switch_at": Json::string(self.last_switch_at),
    "last_reason": Json::string(self.last_reason),
    "total_used": Json::number(total_used.to_double()),
    "free_pool": Json::array(self.config.free_models.map(with_share)),
    "paid_pool": Json::array(self.config.paid_models.map(with_share)),
  })
}
