import { describe, expect, it } from "vitest"

import { clearToken, getToken, getTokenPayload, setToken } from "@/auth/token"
import { makeToken } from "../helpers"

describe("getTokenPayload", () => {
  it("reads the user name and the level", () => {
    setToken(makeToken({ username: "bob", lvl: "Junior" }))

    expect(getTokenPayload()).toMatchObject({ username: "bob", lvl: "Junior" })
  })

  it("reads base64url characters", () => {
    // the payload of a real JWT uses - and _ instead of + and /
    const payload = btoa(JSON.stringify({ username: "~~~???", lvl: "Admin", exp: 9999999999 }))
    const base64url = payload.replace(/\+/g, "-").replace(/\//g, "_")
    expect(base64url).toMatch(/[-_]/)
    setToken(`header.${base64url}.signature`)

    expect(getTokenPayload()?.username).toBe("~~~???")
  })

  it("is null without a token", () => {
    expect(getTokenPayload()).toBeNull()
  })

  it.each(["broken", "a.b.c", "a..c"])("is null for the broken token %s", (token) => {
    setToken(token)

    expect(getTokenPayload()).toBeNull()
  })

  it("is null for an expired token", () => {
    setToken(makeToken({ expiresInSec: -1 }))

    expect(getTokenPayload()).toBeNull()
  })
})

it("clearToken removes the token", () => {
  setToken("token")
  clearToken()

  expect(getToken()).toBeNull()
})
