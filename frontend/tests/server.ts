import { setupServer } from "msw/node"

/** Fake backend: every test adds the answers it needs. */
export const server = setupServer()

export const API = "http://localhost:8000/api/v1"
