import assert from "node:assert/strict"
import test from "node:test"
import { roleHome } from "./roleRouting.js"

test("each role lands in its own workspace", () => {
  assert.equal(roleHome("customer"), "/support")
  assert.equal(roleHome("staff"), "/staff")
  assert.equal(roleHome("reviewer"), "/review")
  assert.equal(roleHome(null), "/login")
})
