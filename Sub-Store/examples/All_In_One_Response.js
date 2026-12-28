async function transformFunction(res) {
  if (typeof res.body !== "string" || !/^proxies\s*:/m.test(res.body)) return res
  const yaml = ProxyUtils.yaml
  const config = yaml.safeLoad(res.body)
  if (!Array.isArray(config.proxies)) return res
  const url = "https://cdn.jsdelivr.net/gh/guyuuan/ACL4SSR@c1af423a5d9b4f9173acf3582c56c0a086a905f2/Sub-Store/ACL4SSR_Online_All_In_One.yaml"
  const response = await $substore.http.get({ url })
  const template = yaml.safeLoad(response.body)
  const groups = template["proxy-groups"]
  if (!groups?.length || !template.rules?.length || !template["rule-providers"]) {
    throw new Error("ACL4SSR 模板加载失败")
  }
  const missing = new Set()
  for (const g of groups) {
    if (!g.filter?.startsWith("(?i)")) continue
    const re = new RegExp(g.filter.slice(4), "i")
    if (!config.proxies.some(p => re.test(p.name))) missing.add(g.name)
  }
  config["proxy-groups"] = groups.filter(g => !missing.has(g.name))
  for (const g of config["proxy-groups"]) {
    if (g.proxies) g.proxies = g.proxies.filter(n => !missing.has(n))
  }
  config["rule-providers"] = template["rule-providers"]
  config.rules = template.rules
  res.body = yaml.safeDump(config)
  return res
}
