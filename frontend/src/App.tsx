import { useEffect } from "react";
import { Route, Routes, useNavigate } from "react-router-dom";

import { setUnauthorizedHandler } from "./api/client";
import { NotFound } from "./pages/NotFound";
import { NotInvited } from "./pages/NotInvited";
import { SignedIn } from "./pages/SignedIn";
import { SignIn } from "./pages/SignIn";
import { RequireUser } from "./routes/RequireUser";

export function App() {
  const navigate = useNavigate();

  useEffect(
    () => setUnauthorizedHandler(() => void navigate("/sign-in", { replace: true })),
    [navigate],
  );

  return (
    <Routes>
      <Route
        path="/"
        element={<RequireUser>{(user) => <SignedIn email={user.email} />}</RequireUser>}
      />
      <Route path="/sign-in" element={<SignIn />} />
      <Route path="/not-invited" element={<NotInvited />} />
      <Route path="*" element={<NotFound />} />
    </Routes>
  );
}
