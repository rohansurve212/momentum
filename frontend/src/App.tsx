import { useEffect } from "react";
import { Route, Routes, useNavigate } from "react-router-dom";

import { setUnauthorizedHandler } from "./api/client";
import { Consent } from "./pages/Consent";
import { NotFound } from "./pages/NotFound";
import { NotInvited } from "./pages/NotInvited";
import { PlanPreview } from "./pages/PlanPreview";
import { Profile } from "./pages/Profile";
import { Readiness } from "./pages/Readiness";
import { SignIn } from "./pages/SignIn";
import { StepPlaceholder } from "./pages/StepPlaceholder";
import { StepGuard } from "./routes/StepGuard";
import { STEP_PATHS } from "./routes/steps";

export function App() {
  const navigate = useNavigate();

  useEffect(
    () => setUnauthorizedHandler(() => void navigate("/sign-in", { replace: true })),
    [navigate],
  );

  return (
    <Routes>
      <Route element={<StepGuard />}>
        <Route path={STEP_PATHS.consent} element={<Consent />} />
        <Route path={STEP_PATHS.readiness} element={<Readiness />} />
        <Route path={STEP_PATHS.profile} element={<Profile />} />
        <Route path={STEP_PATHS.plan} element={<PlanPreview />} />
        <Route path={STEP_PATHS.complete} element={<StepPlaceholder title="Momentum" />} />
      </Route>
      <Route path="/sign-in" element={<SignIn />} />
      <Route path="/not-invited" element={<NotInvited />} />
      <Route path="*" element={<NotFound />} />
    </Routes>
  );
}
