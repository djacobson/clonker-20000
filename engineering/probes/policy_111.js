// Exercise the reviewed rule offline. No polkit installation or system bus.
const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");
let rule;
const polkit = {Result: {YES: true}, addRule: fn => { rule = fn; }};
vm.runInNewContext(fs.readFileSync("deployment/49-clonker.rules", "utf8"), {polkit});
const subject = {user: "clonker-svc", system_unit: "clonker.service", no_new_privileges: true};
for (const name of ["power-off", "power-off-multiple-sessions"]) {
    const action = {id: "org.freedesktop.login1." + name};
    assert.equal(rule(action, subject), true);
    for (const other of [{user: "root"}, {system_unit: "other.service"},
                         {no_new_privileges: false}, {no_new_privileges: undefined},
                         {system_unit: undefined}]) {
        assert.equal(rule(action, {...subject, ...other}), undefined);
    }
}
for (const name of ["reboot", "reboot-multiple-sessions", "power-off-ignore-inhibit",
                    "suspend", "halt", "power-off-extra"]) {
    assert.equal(rule({id: "org.freedesktop.login1." + name}, subject), undefined);
}
