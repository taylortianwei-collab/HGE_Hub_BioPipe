import { useEffect, useRef, useState } from 'react';

type UsePollingOptions = {
  enabled: boolean;
  intervalMs: number;
  onPoll: () => void | Promise<void>;
};

function getIsDocumentVisible() {
  if (typeof document === 'undefined') {
    return true;
  }

  return !document.hidden;
}

export function usePolling({ enabled, intervalMs, onPoll }: UsePollingOptions) {
  const savedOnPoll = useRef(onPoll);
  const [isDocumentVisible, setIsDocumentVisible] = useState(getIsDocumentVisible);

  useEffect(() => {
    savedOnPoll.current = onPoll;
  }, [onPoll]);

  useEffect(() => {
    if (typeof document === 'undefined') {
      return undefined;
    }

    const handleVisibilityChange = () => {
      const nextIsVisible = getIsDocumentVisible();
      setIsDocumentVisible(nextIsVisible);

      if (enabled && nextIsVisible) {
        void savedOnPoll.current();
      }
    };

    document.addEventListener('visibilitychange', handleVisibilityChange);

    return () => {
      document.removeEventListener('visibilitychange', handleVisibilityChange);
    };
  }, [enabled]);

  useEffect(() => {
    if (!enabled || !isDocumentVisible) {
      return undefined;
    }

    const timerId = window.setInterval(() => {
      void savedOnPoll.current();
    }, intervalMs);

    return () => {
      window.clearInterval(timerId);
    };
  }, [enabled, intervalMs, isDocumentVisible]);

  return {
    isActive: enabled && isDocumentVisible,
    isDocumentVisible,
  };
}
