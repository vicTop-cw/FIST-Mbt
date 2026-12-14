// src/server/tool_search.mbt — 工具搜索（AI 自助发现面）
//
// 设计要点（防漂移）：注册表**不做第二份清单**——`instrumented_tool` 每注册一个
// MCP 工具就顺带 push 一条 (name, description, schema)，`tool_search` 只对这个
// 运行时注册表做关键词检索。工具改名/新增/搬文件，搜索面自动跟上，没有"忘了
// 更新清单"这颗雷。CLI 子命令面小而稳定（serve/agent/version/demo/doctor/
// upgrade/help/call），作为内置静态节一起纳入检索。

///|
/// 注册表条目：一个已注册 MCP 工具的元数据快照。
struct ToolMeta {
  name : String
  description : String
  schema : Json
}

///|
/// 运行时全工具注册表：instrumented_tool 注册时逐条填充。
/// 单进程 async 模型下无并发写（注册都发生在启动阶段）。
let tool_registry : Array[ToolMeta] = []

///|
/// CLI 子命令静态节（kind=cli）。MoonBit CLI 的子命令清单由 cmd/cli/subcmd.mbt
/// 单一真源看管，这里只留一行摘要 + 指路 `fist help`，不复制长描述。
fn cli_builtin_meta() -> Array[(String, String)] {
  [
    (
      "serve", "启动 MCP server（stdio 传输），AI 客户端的标准入口，全部工具经此暴露",
    ),
    ("agent", "agent 子命令族（run_agent），用法见 fist help"),
    ("version", "打印版本号（与 moon.mod / serverInfo.version 同源）"),
    ("demo", "七态闭环自包含演示（不连真库）"),
    ("doctor", "健康体检：工具链 / 库路径 / 数据目录自检"),
    ("upgrade", "自升级入口"),
    ("help", "帮助主题（fist help [topic]）"),
    (
      "call", "经网关调用任意 MCP 工具（fist-mbt call <tool> …），脚本化调用面",
    ),
  ]
}

///|
/// keyword 拆分：空格分隔多关键词，AND 语义；统一小写做大小写不敏感匹配。
fn split_keywords(kw : String) -> Array[String] {
  let out : Array[String] = []
  let mut sb = StringBuilder()
  for ch in kw {
    if ch == ' ' || ch == '\t' {
      let t = sb.to_string().trim().to_owned()
      if t != "" {
        out.push(t)
      }
      sb = StringBuilder()
    } else {
      sb.write_char(ch)
    }
  }
  let last = sb.to_string().trim().to_owned()
  if last != "" {
    out.push(last)
  }
  out
}

///|
/// 命中判定：所有关键词都在文本中出现（AND）。返回得分：全中名称=2，仅中描述=1，未中=0。
fn meta_score(name_l : String, desc_l : String, kws : Array[String]) -> Int32 {
  let mut in_name = true
  let mut in_desc = true
  for k in kws {
    if not(name_l.contains(k)) {
      in_name = false
    }
    if not(desc_l.contains(k)) {
      in_desc = false
    }
  }
  if in_name {
    2
  } else if in_desc {
    1
  } else {
    0
  }
}

///|
/// 从 input_schema 提取参数名数组（复用 schema_properties，与 BUG-19 校验同一口径）。
fn tool_params(schema : Json) -> Array[String] {
  schema_properties(schema)
}

///|
/// tool_search 核心：对运行时注册表 + CLI 静态节做检索，返回 JSON。
/// 空 keyword = 列出全部（引导性浏览）；limit 钳制单节返回数。
fn tool_search_impl(keyword : String, limit : Int32) -> Json {
  let kws = split_keywords(keyword.to_lower())
  let eff_limit = if limit < 1 { 20 } else if limit > 100 { 100 } else { limit }
  let tools : Array[Json] = []
  let mut total = 0
  for meta in tool_registry {
    let name_l = meta.name.to_lower()
    let desc_l = meta.description.to_lower()
    let score = if kws.length() == 0 {
      1
    } else {
      meta_score(name_l, desc_l, kws)
    }
    if score > 0 {
      total = total + 1
      if tools.length() < eff_limit {
        let params : Array[Json] = []
        for p in tool_params(meta.schema) {
          params.push(Json::string(p))
        }
        let item : Map[String, Json] = Map([
          ("kind", Json::string("mcp")),
          ("name", Json::string(meta.name)),
          ("score", Json::number(score.to_double())),
          ("params", Json::array(params)),
          ("description", Json::string(meta.description)),
        ])
        tools.push(Json::object(item))
      }
    }
  }
  let clis : Array[Json] = []
  let mut cli_total = 0
  for (name, desc) in cli_builtin_meta() {
    let name_l = name.to_lower()
    let desc_l = desc.to_lower()
    let score = if kws.length() == 0 {
      1
    } else {
      meta_score(name_l, desc_l, kws)
    }
    if score > 0 {
      cli_total = cli_total + 1
      if clis.length() < eff_limit {
        let item : Map[String, Json] = Map([
          ("kind", Json::string("cli")),
          ("name", Json::string(name)),
          ("score", Json::number(score.to_double())),
          ("description", Json::string(desc)),
        ])
        clis.push(Json::object(item))
      }
    }
  }
  let out : Map[String, Json] = Map([
    ("keyword", Json::string(keyword)),
    ("total_mcp", Json::number(total.to_double())),
    ("total_cli", Json::number(cli_total.to_double())),
    ("shown_limit", Json::number(eff_limit.to_double())),
    ("tools", Json::array(tools)),
    ("cli", Json::array(clis)),
    (
      "hint",
      Json::string(
        "调用细节看 tools/list 的 inputSchema；CLI 细节看 fist help [topic]",
      ),
    ),
  ])
  Json::object(out)
}
