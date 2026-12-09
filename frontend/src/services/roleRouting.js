export function roleHome(role) {
  if (role === "reviewer") return "/review"
  if (role === "staff") return "/staff"
  if (role === "customer") return "/support"
  return "/login"
}
