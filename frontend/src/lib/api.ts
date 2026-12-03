import { api } from '../api'

export interface SampleTestCase {
  id: number
  description: string
  input_data: Record<string, unknown>
  expected_output: unknown
}

export interface Question {
  id: number
  title: string
  description: string
  difficulty: 'EASY' | 'MEDIUM' | 'HARD'
  topics: string[]
  top_companies: string[]
  source_name: string
  source_url: string
  source_license: string
  is_solved: boolean
  max_xp: number
  attempt_count: number
  next_attempt_multiplier_percent: number
  recommendation_score: string | null
  sample_test_cases: SampleTestCase[]
  starter_code: string
}

// Hidden (grading-only) cases come back without inputs or expected output.
export interface HiddenTestCase {
  id: number
  description: string
  is_hidden: true
}

export interface TestResult {
  test_case: (SampleTestCase & { is_hidden?: false }) | HiddenTestCase
  passed: boolean
  actual_output: unknown
  error_message: string | null
  execution_time_ms: number | null
}

export interface Submission {
  id: number
  question: number
  language: string
  source_code: string
  status: 'PENDING' | 'PASSED' | 'FAILED' | 'ERROR'
  question_title: string
  question_difficulty: Question['difficulty']
  question_topics: string[]
  is_first_solve: boolean
  question_progress: { first_solved_at: string | null; attempt_count: number; best_passed_tests: number } | null
  passed_tests: number
  total_tests: number
  xp_earned: number
  rewards: SubmissionRewards
  xp_value: number
  previous_xp_value: number | null
  xp_breakdown: {
    max_xp: number
  attempt_count: number
  next_attempt_multiplier_percent: number
    progress_xp_pool: number
    passed_tests: number
    total_tests: number
    full_solve: boolean
    test_xp: number
    attempt_number: number
    free_attempts: number
    attempt_penalty_percent: number
    min_attempt_multiplier_percent: number
    attempt_multiplier_percent: number
    xp: number
  }
  created_at: string
  test_results: TestResult[]
}

export function getQuestion(id: number | string) {
  return api<Question>(`/questions/${id}/`)
}

export interface LearningResources {
  topic: string
  available: boolean
  // true = GitHub unreachable; these are the last results saved by the backend
  stale: boolean
  resources: { name: string; url: string; description: string; stars: number; language: string }[]
}

export function getQuestionResources(questionId: number) {
  return api<LearningResources>(`/questions/${questionId}/resources/`)
}

export function runCode(questionId: number, params: { language: string; source_code: string }) {
  return api<TestResult[]>(`/questions/${questionId}/run/`, { method: 'POST', body: params })
}

export function submitCode(questionId: number, params: { language: string; source_code: string }) {
  return api<Submission>(`/questions/${questionId}/submissions/`, { method: 'POST', body: params })
}

type DifficultyCounts = Record<Question['difficulty'], number>

export interface UserProgress {
  total_xp: number
  level: { level: number; title: string; xp_into_level: number; xp_for_next_level: number }
  current_streak: number
  longest_streak: number
  questions_solved: number
  questions_attempted: number
  total_questions: number
  solved_by_difficulty: DifficultyCounts
  total_by_difficulty: DifficultyCounts
  continue_question: {
    question_id: number
    title: string
    difficulty: Question['difficulty']
    best_passed_tests: number
    total_tests: number
    last_worked_at: string
  } | null
  topic_progress: { topic: string; solved: number; total: number; percentage: number }[]
  xp_last_7_days: { date: string; xp: number }[]
  streak_freezes: number
  company_readiness: { company: string; percent: number; focus_topics: string[] } | null
  activity_calendar: { date: string; count: number }[]
}

export interface Activity {
  submission_id: number
  question_title: string
  difficulty: Question['difficulty']
  status: Submission['status']
  passed_tests: number
  total_tests: number
  xp_earned: number
  created_at: string
}

export interface FriendActivity {
  username: string
  question_title: string
  difficulty: Question['difficulty']
  xp_earned: number
  solved_at: string
  in_group: boolean
}

export function getSubmission(id: number | string) {
  return api<Submission>(`/submissions/${id}/`)
}

export function getMyActivity() {
  return api<Activity[]>('/progress/activity/')
}

export function getFriendsActivity() {
  return api<FriendActivity[]>('/social/activity/')
}

export function getMyProgress() {
  return api<UserProgress>('/progress/me/')
}

/** What a submission earned beyond question XP (see progress.services). */
export interface SubmissionRewards {
  bonuses?: { label: string; xp: number }[]
  personal_best?: { runtime_ms: number; previous_ms: number }
  badges?: { code: string; name: string; icon: string }[]
  freeze_used?: boolean
}

export interface Badge {
  code: string
  name: string
  description: string
  icon: string
  earned_at: string | null
}

export const getBadges = () => api<Badge[]>('/progress/badges/')

export interface DailyChallenge {
  date: string
  question: { id: number; title: string; difficulty: 'EASY' | 'MEDIUM' | 'HARD' }
  multiplier: number
  status: 'OPEN' | 'DONE' | 'ALREADY_SOLVED'
  resets_at: string
}

export const getDailyChallenge = () => api<DailyChallenge | null>('/progress/daily/')

export function getUnsolvedQuestions() {
  return api<Question[]>('/questions/?solved=false')
}

export function listQuestions(filters: Record<string, string>) {
  const query = new URLSearchParams(Object.entries(filters).filter(([, v]) => v))
  return api<Question[]>(`/questions/?${query}`)
}

export function getRecommendedQuestions() {
  return api<Question[]>('/questions/recommendations/')
}

export function getQuestionSubmissions(questionId: number) {
  return api<Submission[]>(`/questions/${questionId}/submissions/`)
}

export function getMe() {
  return api<{ id: number; username: string; target_company: string | null; show_online: boolean }>('/auth/me/')
}

export const setShowOnline = (show_online: boolean) =>
  api('/auth/me/', { method: 'PATCH', body: { show_online } })

export function getCompanies() {
  return api<{ companies: { id: number; name: string }[] }>('/auth/onboarding-options/')
}

export interface SocialUser {
  id: number
  username: string
  total_xp: number
  current_streak: number
  // Active in the last 2 minutes (only shared with friends / group members).
  is_online?: boolean
  last_seen?: string | null
}

export interface UserSearchResult extends SocialUser {
  relationship_status: 'NONE' | 'FRIENDS' | 'PENDING_OUTGOING' | 'PENDING_INCOMING'
}

export interface FriendRequest {
  id: number
  sender_username: string
  receiver_username: string
}

export interface Group {
  id: number
  name: string
  max_members: number
  members: (SocialUser & { status: 'ACTIVE' | 'INVITED' })[]
}

export interface GroupState {
  group: Group | null
  invites: { id: number; invited_by: string | null; group: Group }[]
}

export interface LeaderboardRow extends SocialUser {
  rank: number
  title: string
}

export const searchUsers = (search: string) =>
  api<UserSearchResult[]>(`/social/users/?search=${encodeURIComponent(search)}`)
export const sendFriendRequest = (username: string) =>
  api<FriendRequest>('/social/friend-requests/', { method: 'POST', body: { username } })
export const getFriendRequests = () =>
  api<{ incoming: FriendRequest[]; outgoing: FriendRequest[] }>('/social/friend-requests/')
export const respondToFriendRequest = (id: number, action: 'accept' | 'reject') =>
  api(`/social/friend-requests/${id}/${action}/`, { method: 'POST' })
export const getFriends = () => api<SocialUser[]>('/social/friends/')
export const removeFriend = (userId: number) => api(`/social/friends/${userId}/`, { method: 'DELETE' })

export const getGroup = () => api<GroupState>('/social/group/')
export const createGroup = (name: string) => api<Group>('/social/group/', { method: 'POST', body: { name } })
export const inviteToGroup = (username: string) =>
  api<Group>('/social/group/invites/', { method: 'POST', body: { username } })
export const respondToGroupInvite = (id: number, action: 'accept' | 'decline') =>
  api(`/social/group/invites/${id}/${action}/`, { method: 'POST' })
export const leaveGroup = () => api('/social/group/leave/', { method: 'POST' })

export interface GroupGoal {
  id: number
  title: string
  target_count: number
  difficulty: 'EASY' | 'MEDIUM' | 'HARD' | null
  deadline: string | null
  status: 'ACTIVE' | 'COMPLETED' | 'EXPIRED'
  created_by: string | null
  completed_at: string | null
  can_delete: boolean
  progress: number
  members: { username: string; solved: number }[]
}

export const getGroupGoals = () => api<GroupGoal[]>('/social/group/goals/')
export const createGroupGoal = (goal: {
  title: string
  target_count: number
  difficulty: string
  deadline: string
}) => api<GroupGoal>('/social/group/goals/', { method: 'POST', body: goal })
export const deleteGroupGoal = (id: number) => api(`/social/group/goals/${id}/`, { method: 'DELETE' })
export const getGroupLeaderboard = () => api<LeaderboardRow[]>('/social/leaderboard/?scope=group')
