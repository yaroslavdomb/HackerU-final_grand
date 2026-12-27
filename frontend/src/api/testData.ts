import { apiClient } from "@/api/client"

// the same as AdminTestDataIn in backend/src/gen_test_data/schemas.py
export type TestDataIn = {
  users_count: number
  tasks_per_user: number
  actions_per_user: number
  should_clean_db_before: boolean
}

// the same as AdminTestDataOut in backend/src/gen_test_data/schemas.py
export type TestDataOut = {
  users: string[]
}

export async function generateTestData(data: TestDataIn): Promise<TestDataOut> {
  const response = await apiClient.post<TestDataOut>("/api/v1/admin/gen-data", data)
  return response.data
}
