import {
  createBrowserRouter,
  createRoutesFromElements,
  Navigate,
  Route,
  RouterProvider,
  useLocation,
  useSearchParams,
} from 'react-router-dom';
import { AppShell, BareShell, FocusShell, GuestShell } from './components/AppShell';
import { Button, LoadError, PageLoader } from './components/ui';
import { useAuth } from './context/AuthContext';
import { useI18n } from './i18n/I18nProvider';
import Admin from './pages/Admin';
import { Login, Register } from './pages/Auth';
import CardEditor from './pages/CardEditor';
import Dashboard from './pages/Dashboard';
import DeckDetail from './pages/DeckDetail';
import Decks from './pages/Decks';
import Explore from './pages/Explore';
import Group from './pages/Group';
import Groups from './pages/Groups';
import ImportCards from './pages/ImportCards';
import JoinGroup from './pages/JoinGroup';
import Landing from './pages/Landing';
import Messages from './pages/Messages';
import NotFound from './pages/NotFound';
import Profile from './pages/Profile';
import Quiz from './pages/Quiz';
import Room from './pages/Room';
import Search from './pages/Search';
import Study from './pages/Study';
import VerifyEmail from './pages/VerifyEmail';
import { safeNext } from './lib/safeRedirect';

/** Сервер не ответил при проверке входа: вход не сбрасываем, предлагаем повторить. */
function SessionError() {
  const { t } = useI18n();
  const { error, checkSession } = useAuth();
  return (
    <BareShell>
      <div className="stack">
        <LoadError error={error} />
        <div className="row">
          <Button variant="primary" icon="refresh" onClick={checkSession}>
            {t('common.retry')}
          </Button>
        </div>
      </div>
    </BareShell>
  );
}

/**
 * Только для вошедших. Почта не подтверждена — сначала экран с кодом из письма (задание 6/3):
 * пока код не введён, остальное приложение закрыто.
 */
function RequireAuth({ children }) {
  const { status, user } = useAuth();
  const location = useLocation();
  if (status === 'loading') return <PageLoader />;
  if (status === 'error') return <SessionError />;
  const next = encodeURIComponent(location.pathname + location.search);
  if (status !== 'authenticated') return <Navigate to={`/login?next=${next}`} replace />;
  if (!user.email_verified) return <Navigate to={`/verify-email?next=${next}`} replace />;
  return children;
}

function GuestOnly({ children }) {
  const { status, user } = useAuth();
  const [params] = useSearchParams();
  if (status === 'loading') return <PageLoader />;
  if (status === 'error') return <SessionError />;
  if (status === 'authenticated') {
    return <Navigate to={user.email_verified ? safeNext(params.get('next')) : '/verify-email'} replace />;
  }
  return children;
}

function RequireAdmin({ children }) {
  const { isAdmin } = useAuth();
  return isAdmin ? children : <NotFound embedded />;
}

// Общий маршрутизатор позволяет квизу подтвердить переход по ссылке и кнопкой «Назад» в браузере.
const router = createBrowserRouter(
  createRoutesFromElements(
    <>
      <Route
        element={
          <GuestOnly>
            <GuestShell />
          </GuestOnly>
        }
      >
        <Route path="/" element={<Landing />} />
        <Route path="/login" element={<Login />} />
        <Route path="/register" element={<Register />} />
      </Route>

      {/* ссылка из письма открывается и без входа (например, на телефоне), поэтому — вне RequireAuth */}
      <Route
        path="/verify-email"
        element={
          <BareShell>
            <VerifyEmail />
          </BareShell>
        }
      />

      <Route
        element={
          <RequireAuth>
            <AppShell />
          </RequireAuth>
        }
      >
        <Route path="/today" element={<Dashboard />} />
        <Route path="/decks" element={<Decks />} />
        <Route path="/decks/:deckId" element={<DeckDetail />} />
        <Route path="/decks/:deckId/cards/new" element={<CardEditor />} />
        <Route path="/decks/:deckId/cards/:cardId/edit" element={<CardEditor />} />
        <Route path="/decks/:deckId/import" element={<ImportCards />} />
        <Route path="/explore" element={<Explore />} />
        <Route path="/search" element={<Search />} />
        <Route path="/groups" element={<Groups />} />
        <Route path="/groups/:groupId" element={<Group />} />
        <Route path="/rooms/:roomId" element={<Room />} />
        <Route path="/join/:code" element={<JoinGroup />} />
        <Route path="/messages" element={<Messages />} />
        <Route path="/messages/:peerId" element={<Messages />} />
        <Route path="/profile" element={<Profile />} />
        <Route
          path="/admin"
          element={
            <RequireAdmin>
              <Admin />
            </RequireAdmin>
          }
        />
      </Route>

      <Route
        element={
          <RequireAuth>
            <FocusShell />
          </RequireAuth>
        }
      >
        <Route path="/study/:deckId" element={<Study />} />
        <Route path="/quiz/:deckId" element={<Quiz />} />
      </Route>

      <Route path="*" element={<NotFound />} />
    </>,
  ),
  { future: { v7_relativeSplatPath: true } },
);

export default function App() {
  return <RouterProvider router={router} future={{ v7_startTransition: true }} />;
}
