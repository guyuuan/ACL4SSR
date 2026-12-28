const assert = require("node:assert/strict")
const fs = require("node:fs")
const vm = require("node:vm")

const { template, regions } = JSON.parse(fs.readFileSync(0, "utf8"))
const script = fs.readFileSync(process.argv[2], "utf8")
const run = input => JSON.parse(vm.runInNewContext(
  script + "\nJSON.stringify(main(config))", { config: structuredClone(input) }, { timeout: 2000 }
))

const results = []
for (const names of [[], [regions["香港"]], Object.values(regions)]) {
  const settings = { dns: { enable: false }, tun: { enable: false } }
  const proxies = names.map(name => ({ name, type: "socks5", server: "127.0.0.1", port: 1080 }))
  const result = run({ ...settings, proxies })
  const groups = template["proxy-groups"]
  const missing = new Set(groups.filter(group =>
    Object.entries(regions).some(([region, sample]) =>
      group.name.endsWith(region + "节点") && !names.includes(sample))
  ).map(group => group.name))
  const expected = groups.filter(group => !missing.has(group.name)).map(group => {
    if (!group.proxies) return group
    const members = group.proxies.filter(name => !missing.has(name))
    return { ...group, proxies: members.length ? members : ["REJECT"] }
  })
  assert.deepEqual(result, { ...template, ...settings, proxies, "proxy-groups": expected })
  assert.deepEqual(run(result), result)
  results.push(result)
}
process.stdout.write(JSON.stringify(results))

// Stub the YAML codec here. The real response starts with a proxies key.
const yaml = {
  safeLoad: () => ({ proxies: results[1].proxies }),
  safeDump: JSON.stringify
}
const transform = body => vm.runInNewContext(
  script + "\ntransformFunction({body}).body",
  { body, ProxyUtils: { yaml } }, { timeout: 2000 }
)
for (const body of ["ss://example", "[]", "dns: {}"]) assert.equal(transform(body), body)
assert.deepEqual(JSON.parse(transform("proxies: []")), run({ proxies: results[1].proxies }))
