import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { ProfileProvider } from "./app/ProfileContext";
import { AppShell } from "./layout/AppShell";
import { CallEnd } from "./screens/CallEnd";
import { CallReport } from "./screens/CallReport";
import { CallScreen } from "./screens/CallScreen";
import { Dashboard } from "./screens/Dashboard";
import { ExamReportScreen } from "./screens/ExamReport";
import { ExamScreen } from "./screens/Exam";
import { Gradebook } from "./screens/Gradebook";
import { Onboarding } from "./screens/Onboarding";
import { Reviews } from "./screens/Reviews";
import { Scenarios } from "./screens/Scenarios";
import { SettingsScreen } from "./screens/Settings";
import { SkillsPath } from "./screens/SkillsPath";

/** Les routes de l'application ; l'appel, l'examen et l'onboarding sont en plein écran. */
export function AppRoutes() {
  return (
    <Routes>
      <Route path="/bienvenue" element={<Onboarding />} />
      <Route path="/appel" element={<CallScreen />} />
      <Route path="/appel/fin" element={<CallEnd />} />
      <Route path="/examen" element={<ExamScreen />} />
      <Route element={<AppShell />}>
        <Route index element={<Dashboard />} />
        <Route path="/parcours" element={<SkillsPath />} />
        <Route path="/revisions" element={<Reviews />} />
        <Route path="/scenarios" element={<Scenarios />} />
        <Route path="/carnet" element={<Gradebook />} />
        <Route path="/carnet/:tab" element={<Gradebook />} />
        <Route path="/bilan/:id" element={<CallReport />} />
        <Route path="/examen/bulletin/:id" element={<ExamReportScreen />} />
        <Route path="/parametres" element={<SettingsScreen />} />
      </Route>
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}

export function App() {
  return (
    <BrowserRouter>
      <ProfileProvider>
        <AppRoutes />
      </ProfileProvider>
    </BrowserRouter>
  );
}
