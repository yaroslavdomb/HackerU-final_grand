const TOKEN_KEY = "access_token"

export type TokenPayload = {
  username: string
  lvl: string
  exp: number
}

export function getToken(): string | null {
  return localStorage.getItem(TOKEN_KEY)
}

export function setToken(token: string): void {
  localStorage.setItem(TOKEN_KEY, token)
}

export function clearToken(): void {
  localStorage.removeItem(TOKEN_KEY)
}

/** Reads the payload of the stored JWT; null when there is no token, it is broken or expired. */
export function getTokenPayload(): TokenPayload | null {
  const token = getToken()
  if (!token) {
    return null
  }
  try {
    const base64 = token.split(".")[1].replace(/-/g, "+").replace(/_/g, "/")
    const payload = JSON.parse(atob(base64)) as TokenPayload
    if (payload.exp * 1000 <= Date.now()) {
      return null
    }
    return payload
  } catch {
    return null
  }
}
