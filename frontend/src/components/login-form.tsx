import { useState, type SubmitEvent } from "react";
import axios from "axios";
import { cn } from "cn";
import { Link, useNavigate } from "react-router";
import { Check } from "lucide-react";

import { login } from "@/api/auth";
import { setToken } from "@/auth/token";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Field, FieldDescription, FieldError, FieldGroup, FieldLabel } from "@/components/ui/field";
import { Input } from "@/components/ui/input";

type ValidationDetail = { msg: string };

function toErrorMessage(error: unknown): string {
  if (!axios.isAxiosError(error) || !error.response) {
    return "Server is unavailable, try again later";
  }
  const { status, data } = error.response;
  if (status === 401) {
    return "Invalid username or password";
  }
  if (status === 422 && Array.isArray(data?.detail)) {
    return (data.detail as ValidationDetail[]).map((item) => item.msg).join("; ");
  }
  if (status === 429) {
    return typeof data?.detail === "string" ? data.detail : "Too many attempts, try again later";
  }
  return typeof data?.detail === "string" ? data.detail : "Login failed";
}

export function LoginForm({ className, ...props }: React.ComponentProps<"div">) {
  const navigate = useNavigate();
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [isLoading, setIsLoading] = useState(false);

  async function handleSubmit(event: SubmitEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);
    setIsLoading(true);
    try {
      const { token } = await login(username, password);
      setToken(token);
      navigate("/main", { replace: true });
    } catch (err) {
      setError(toErrorMessage(err));
    } finally {
      setIsLoading(false);
    }
  }

  return (
    <div className={cn("flex flex-col gap-6", className)} {...props}>
      <Card className="border border-gray-400 bg-blue-200">
        <CardHeader>
          <CardTitle>
            <h1>Login</h1>
          </CardTitle>
        </CardHeader>
        <CardContent>
          <form onSubmit={handleSubmit}>
            <FieldGroup>
              <Field>
                <FieldLabel htmlFor="username">
                  Username
                  {username === "" ? (
                    <span className="text-destructive">*</span>
                  ) : (
                    <Check className="size-4 text-green-600" />
                  )}
                </FieldLabel>
                <Input
                  id="username"
                  type="text"
                  autoComplete="username"
                  className="bg-white"
                  value={username}
                  onChange={(event) => setUsername(event.target.value)}
                  required
                />
              </Field>
              <Field>
                <FieldLabel htmlFor="password">
                  Password
                  {password === "" ? (
                    <span className="text-destructive">*</span>
                  ) : (
                    <Check className="size-4 text-green-600" />
                  )}
                </FieldLabel>
                <Input
                  id="password"
                  type="password"
                  autoComplete="current-password"
                  className="bg-white"
                  value={password}
                  onChange={(event) => setPassword(event.target.value)}
                  required
                />
              </Field>
              {error && <FieldError>{error}</FieldError>}
              <Field>
                <Button type="submit" disabled={isLoading}>
                  {isLoading ? "Logging in..." : "Login"}
                </Button>
                <FieldDescription className="text-center">
                  Don&apos;t have an account? Welcome to <Link to="/register">Registration</Link>!
                </FieldDescription>
              </Field>
            </FieldGroup>
          </form>
        </CardContent>
      </Card>
    </div>
  );
}
