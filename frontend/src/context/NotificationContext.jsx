import { createContext, useCallback, useContext, useEffect, useState } from 'react';
import { notificationsApi } from '../api/endpoints';
import { useAuth } from './AuthContext';

const NotificationContext = createContext(null);

export function NotificationProvider({ children }) {
  const { isAuthenticated } = useAuth();
  const [unreadCount, setUnreadCount] = useState(0);
  const [recentNotifications, setRecentNotifications] = useState([]);

  const refreshNotifications = useCallback(async () => {
    if (!isAuthenticated) {
      setUnreadCount(0);
      setRecentNotifications([]);
      return;
    }
    try {
      const data = await notificationsApi.list({ limit: 10 });
      setUnreadCount(data.unread_count ?? 0);
      setRecentNotifications(data.items || []);
    } catch {
      // Non-fatal background sync error
    }
  }, [isAuthenticated]);

  useEffect(() => {
    refreshNotifications();
  }, [refreshNotifications]);

  useEffect(() => {
    if (!isAuthenticated) return undefined;

    const handleVisibility = () => {
      if (document.visibilityState === 'visible') {
        refreshNotifications();
      }
    };
    const intervalId = window.setInterval(() => {
      if (document.visibilityState === 'visible') {
        refreshNotifications();
      }
    }, 60_000);

    document.addEventListener('visibilitychange', handleVisibility);
    return () => {
      window.clearInterval(intervalId);
      document.removeEventListener('visibilitychange', handleVisibility);
    };
  }, [isAuthenticated, refreshNotifications]);

  const markRead = async (notificationId) => {
    const updated = await notificationsApi.markRead(notificationId);
    setRecentNotifications((prev) =>
      prev.map((n) => (n.id === notificationId ? { ...n, is_read: true } : n))
    );
    setUnreadCount((prev) => Math.max(0, prev - 1));
    return updated;
  };

  const markAllRead = async () => {
    const res = await notificationsApi.markAllRead();
    setRecentNotifications((prev) => prev.map((n) => ({ ...n, is_read: true })));
    setUnreadCount(0);
    return res;
  };

  return (
    <NotificationContext.Provider
      value={{
        unreadCount,
        recentNotifications,
        refreshNotifications,
        markRead,
        markAllRead,
      }}
    >
      {children}
    </NotificationContext.Provider>
  );
}

export function useNotifications() {
  const ctx = useContext(NotificationContext);
  if (!ctx) throw new Error('useNotifications must be used inside NotificationProvider.');
  return ctx;
}
