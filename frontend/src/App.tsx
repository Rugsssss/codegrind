import { Navigate, Route, Routes } from 'react-router-dom'
import AuthRoute from './components/AuthRoute'
import Coding from './pages/Coding'
import Dashboard from './pages/Dashboard'
import GoalSetup from './pages/GoalSetup'
import Login from './pages/Login'
import QuestionsLibrary from './pages/QuestionsLibrary'
import Results from './pages/Results'
import Submission from './pages/Submission'
import Profile from './pages/Profile'
import Notifications from './pages/Notifications'
import Moderator from './pages/Moderator'

function App() {
  return (
    <>
    <Routes>
      <Route path="/" element={<Navigate to="/login" replace />} />
      <Route element={<AuthRoute key="guest" guestOnly />}>
        <Route path="/login" element={<Login mode="login" />} />
        <Route path="/signup" element={<Login mode="signup" />} />
      </Route>
      <Route element={<AuthRoute key="user" />}>
        <Route path="/goal-setup" element={<GoalSetup />} />
        <Route path="/dashboard" element={<Dashboard />} />
        <Route path="/questions" element={<QuestionsLibrary />} />
        <Route path="/coding/:questionId" element={<Coding />} />
        <Route path="/results" element={<Results />} />
        <Route path="/submissions/:submissionId" element={<Submission />} />
        <Route path="/profile" element={<Profile />} />
        <Route path="/notifications" element={<Notifications />} />
        <Route path="/moderator" element={<Moderator />} />
      </Route>
    </Routes>
    {/* Required by the PXLKIT asset licence (free use with visible attribution). */}
    <footer className="bg-black py-3 text-center text-[11px] text-[#52525b]">
      Pixel art by{' '}
      <a href="https://pxlkit.xyz" target="_blank" rel="noreferrer" className="underline hover:text-[#9bec00]">
        PXLKIT
      </a>
    </footer>
    </>
  )
}

export default App
