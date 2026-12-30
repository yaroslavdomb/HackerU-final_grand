import { useState, type SubmitEvent } from "react";
import axios from "axios";
import { Link, useNavigate } from "react-router";
import { Check, Eye, EyeOff } from "lucide-react";

import { login, register } from "@/api/auth";
import { setToken } from "@/auth/token";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Field, FieldDescription, FieldError, FieldGroup, FieldLabel } from "@/components/ui/field";
import { Input } from "@/components/ui/input";

type FormValues = {
  username: string;
  name: string;
  surname: string;
  phone: string;
  email: string;
  password: string;
  confirmPassword: string;
};

type FieldName = keyof FormValues;

type FieldErrors = Partial<Record<FieldName, string>>;

type ValidationDetail = { msg: string };

const EMPTY_FORM: FormValues = {
  username: "",
  name: "",
  surname: "",
  phone: "",
  email: "",
  password: "",
  confirmPassword: ""
};

// the same rules as backend/src/schemas/user.py
const PHONE_PATTERN = /^\+?[1-9]\d{7,14}$/;
const EMAIL_PATTERN = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

const PASSWORD_RULES = [
  { label: "At least 8 characters", test: (value: string) => value.length >= 8 },
  { label: "At least 1 capital letter", test: (value: string) => /[A-Z]/.test(value) },
  { label: "At least 1 small letter", test: (value: string) => /[a-z]/.test(value) },
  { label: "At least 1 digit", test: (value: string) => /\d/.test(value) },
  { label: "At least 1 of ! @ _", test: (value: string) => /[!@_]/.test(value) }
];

function checkNameLength(value: string): string | undefined {
  if (value.length < 2 || value.length > 50) {
    return "From 2 to 50 characters";
  }
  return undefined;
}

function checkPassword(value: string): string | undefined {
  if (value.length < 8) {
    return "At least 8 characters";
  }
  if (value.length > 255) {
    return "At most 255 characters";
  }
  if (!/[a-z]/.test(value)) {
    return "At least 1 small letter";
  }
  if (!/[A-Z]/.test(value)) {
    return "At least 1 capital letter";
  }
  if (!/\d/.test(value)) {
    return "At least 1 digit";
  }
  if (!/[!@_]/.test(value)) {
    return "At least 1 of ! @ _";
  }
  return undefined;
}

function validate(values: FormValues): FieldErrors {
  const errors: FieldErrors = {
    username: checkNameLength(values.username),
    name: checkNameLength(values.name),
    surname: checkNameLength(values.surname),
    password: checkPassword(values.password)
  };
  if (!PHONE_PATTERN.test(values.phone)) {
    errors.phone = "Optional +, then 8 to 15 digits, not starting with 0";
  }
  if (values.email.length > 30) {
    errors.email = "At most 30 characters";
  } else if (!EMAIL_PATTERN.test(values.email)) {
    errors.email = "Invalid email address";
  }
  if (values.confirmPassword !== values.password) {
    errors.confirmPassword = "Passwords do not match";
  }
  return Object.fromEntries(Object.entries(errors).filter(([, message]) => message)) as FieldErrors;
}

function toErrorMessage(error: unknown): string {
  if (!axios.isAxiosError(error) || !error.response) {
    return "Server is unavailable, try again later";
  }
  const { status, data } = error.response;
  if (status === 409) {
    return "User already exists";
  }
  if (status === 422 && Array.isArray(data?.detail)) {
    return (data.detail as ValidationDetail[]).map((item) => item.msg).join("; ");
  }
  if (status === 429) {
    return typeof data?.detail === "string" ? data.detail : "Too many attempts, try again later";
  }
  return typeof data?.detail === "string" ? data.detail : "Registration failed";
}

export function SignupForm({ ...props }: React.ComponentProps<typeof Card>) {
  const navigate = useNavigate();
  const [values, setValues] = useState<FormValues>(EMPTY_FORM);
  const [fieldErrors, setFieldErrors] = useState<FieldErrors>({});
  const [error, setError] = useState<string | null>(null);
  const [isLoading, setIsLoading] = useState(false);
  const [showPassword, setShowPassword] = useState(false);
  const [showConfirmPassword, setShowConfirmPassword] = useState(false);

  function handleChange(field: FieldName, value: string) {
    setValues((current) => ({ ...current, [field]: value }));
    setFieldErrors((current) => ({ ...current, [field]: undefined }));
  }

  async function handleSubmit(event: SubmitEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);

    const errors = validate(values);
    setFieldErrors(errors);
    if (Object.keys(errors).length > 0) {
      return;
    }

    setIsLoading(true);
    try {
      const { username, name, surname, phone, email, password } = values;
      await register({ username, name, surname, phone, email, password });
      const { token } = await login(values.username, values.password);
      setToken(token);
      navigate("/main", { replace: true });
    } catch (err) {
      setError(toErrorMessage(err));
    } finally {
      setIsLoading(false);
    }
  }

  function isFieldFilled(field: FieldName): boolean {
    return field === "phone" ? /^\+?\d{8,15}$/.test(values.phone) : values[field] !== "";
  }

  const isAllGreen =
    (Object.keys(values) as FieldName[]).every(isFieldFilled) &&
    PASSWORD_RULES.every((rule) => rule.test(values.password)) &&
    values.confirmPassword === values.password;

  /** Connects the input with its error text for screen readers. */
  function errorProps(field: FieldName) {
    return fieldErrors[field] ? { "aria-invalid": true, "aria-describedby": `${field}-error` } : {};
  }

  /** The label with the field error on the same line, pushed to the right. */
  function renderLabel(field: FieldName, label: string) {
    return (
      <div className="flex items-center gap-2">
        <FieldLabel htmlFor={field}>
          {label}
          {!isFieldFilled(field) ? (
            <span className="text-destructive">*</span>
          ) : (
            <Check className="size-4 text-green-600" />
          )}
        </FieldLabel>
        {fieldErrors[field] && (
          <FieldError id={`${field}-error`} className="ml-auto text-right">
            {fieldErrors[field]}
          </FieldError>
        )}
      </div>
    );
  }

  return (
    <Card {...props} className="border border-gray-400 bg-blue-200">
      <CardHeader>
        <CardTitle>
          <h1>Create an account</h1>
        </CardTitle>
      </CardHeader>
      <CardContent>
        <form onSubmit={handleSubmit}>
          <FieldGroup>
            <Field>
              {renderLabel("username", "Username")}
              <Input
                id="username"
                {...errorProps("username")}
                type="text"
                autoComplete="username"
                className="bg-white"
                value={values.username}
                onChange={(event) => handleChange("username", event.target.value)}
                required
              />
            </Field>
            <Field>
              {renderLabel("name", "Name")}
              <Input
                id="name"
                {...errorProps("name")}
                type="text"
                autoComplete="given-name"
                className="bg-white"
                value={values.name}
                onChange={(event) => handleChange("name", event.target.value)}
                required
              />
            </Field>
            <Field>
              {renderLabel("surname", "Surname")}
              <Input
                id="surname"
                {...errorProps("surname")}
                type="text"
                autoComplete="family-name"
                className="bg-white"
                value={values.surname}
                onChange={(event) => handleChange("surname", event.target.value)}
                required
              />
            </Field>
            <Field>
              {renderLabel("phone", "Phone")}
              <Input
                id="phone"
                {...errorProps("phone")}
                type="tel"
                autoComplete="tel"
                className="bg-white"
                placeholder="+972501234567"
                value={values.phone}
                onChange={(event) => handleChange("phone", event.target.value)}
                required
              />
            </Field>
            <Field>
              {renderLabel("email", "Email")}
              <Input
                id="email"
                {...errorProps("email")}
                type="email"
                autoComplete="email"
                className="bg-white"
                placeholder="example@google.com"
                value={values.email}
                onChange={(event) => handleChange("email", event.target.value)}
                required
              />
            </Field>
            <Field>
              {renderLabel("password", "Password")}
              <div className="relative">
                <Input
                  id="password"
                  {...errorProps("password")}
                  type={showPassword ? "text" : "password"}
                  autoComplete="new-password"
                  className="bg-white pr-9"
                  value={values.password}
                  onChange={(event) => handleChange("password", event.target.value)}
                  required
                />
                <button
                  type="button"
                  className="absolute inset-y-0 right-0 flex items-center px-2 text-muted-foreground"
                  onClick={() => setShowPassword((current) => !current)}
                  aria-label={showPassword ? "Hide password" : "Show password"}
                >
                  {showPassword ? <EyeOff className="size-4" /> : <Eye className="size-4" />}
                </button>
              </div>
              <ul className="text-sm">
                {PASSWORD_RULES.map((rule) => {
                  const isMet = rule.test(values.password);
                  return (
                    <li
                      key={rule.label}
                      className={`flex items-center gap-1 ${isMet ? "text-green-600" : "text-destructive"}`}
                    >
                      {isMet && <Check className="size-4" />}
                      {rule.label}
                    </li>
                  );
                })}
              </ul>
            </Field>
            <Field>
              {renderLabel("confirmPassword", "Confirm Password")}
              <div className="relative">
                <Input
                  id="confirmPassword"
                  {...errorProps("confirmPassword")}
                  type={showConfirmPassword ? "text" : "password"}
                  autoComplete="new-password"
                  className="bg-white pr-9"
                  value={values.confirmPassword}
                  onChange={(event) => handleChange("confirmPassword", event.target.value)}
                  onPaste={(event) => event.preventDefault()}
                  required
                />
                <button
                  type="button"
                  className="absolute inset-y-0 right-0 flex items-center px-2 text-muted-foreground"
                  onClick={() => setShowConfirmPassword((current) => !current)}
                  aria-label={showConfirmPassword ? "Hide password" : "Show password"}
                >
                  {showConfirmPassword ? <EyeOff className="size-4" /> : <Eye className="size-4" />}
                </button>
              </div>
              <FieldDescription
                className={
                  values.confirmPassword !== "" && values.confirmPassword === values.password
                    ? "text-green-600"
                    : "text-destructive"
                }
              >
                Please confirm your password.
              </FieldDescription>
            </Field>
            {error && <FieldError>{error}</FieldError>}
            <FieldGroup>
              <Field>
                <Button
                  type="submit"
                  disabled={isLoading || !isAllGreen}
                  className="disabled:bg-gray-600 disabled:opacity-100"
                >
                  Create Account
                </Button>
                <FieldDescription className="px-6 text-center">
                  Already have an account? <Link to="/login">Sign in</Link>
                </FieldDescription>
              </Field>
            </FieldGroup>
          </FieldGroup>
        </form>
      </CardContent>
    </Card>
  );
}
