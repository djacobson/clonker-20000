// Exercise the reviewed rule offline. No polkit installation or system bus.
const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");
let rule;
const polkit = {Result: {YES: true}, addRule: fn => { rule = fn; }};
vm.runInNewContext(fs.readFileSync("deployment/49-clonker.rules", "utf8"), {polkit});
const action = {id: "org.freedesktop.login1.power-off"};
const subject = {user: "clonker-svc", system_unit: "clonker.service", no_new_privileges: true};
assert.equal(rule(action, subject), true);
for (const other of [{user: "root"}, {system_unit: "other.service"},
                     {no_new_privileges: false}, {system_unit: undefined}]) {
    assert.equal(rule(action, {...subject, ...other}), undefined);
}
for (const name of ["reboot", "power-off-multiple-sessions", "power-off-ignore-inhibit"]) {
    assert.equal(rule({id: "org.freedesktop.login1." + name}, subject), undefined);
}
