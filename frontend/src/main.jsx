import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';

import 'katex/dist/katex.min.css';
import './styles/main.scss';

import App from './App';
import { ConfirmProvider } from './components/Dialog';
import { AppearanceProvider } from './context/AppearanceContext';
import { AuthProvider } from './context/AuthContext';
import { RealtimeProvider } from './context/RealtimeContext';
import { ToastProvider } from './context/ToastContext';
import { I18nProvider } from './i18n/I18nProvider';
import { installLogging } from './lib/logger';

// журнал браузера: ошибки JavaScript и неудачные запросы уходят на сервер (задание 6/1)
installLogging();

createRoot(document.getElementById('root')).render(
  <StrictMode>
    {/* язык — снаружи всех: на нём пишутся и уведомления, и страница входа */}
    <I18nProvider>
      <AppearanceProvider>
        <ToastProvider>
          <AuthProvider>
            <RealtimeProvider>
              <ConfirmProvider>
                <App />
              </ConfirmProvider>
            </RealtimeProvider>
          </AuthProvider>
        </ToastProvider>
      </AppearanceProvider>
    </I18nProvider>
  </StrictMode>,
);
