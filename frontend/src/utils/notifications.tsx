import {
  CheckCircleOutlined,
  CloseCircleOutlined,
  ExclamationCircleOutlined,
  InfoCircleOutlined,
} from '@ant-design/icons';
import type { ReactNode } from 'react';
import type { NotificationLevel } from '../api/notifications';

const relativeTimeFormatter = new Intl.RelativeTimeFormat('en', { numeric: 'auto' });

export function formatNotificationRelativeTime(value: string) {
  const targetTime = new Date(value).getTime();

  if (Number.isNaN(targetTime)) {
    return 'Unknown time';
  }

  const elapsedSeconds = Math.round((targetTime - Date.now()) / 1000);
  const absoluteSeconds = Math.abs(elapsedSeconds);

  if (absoluteSeconds < 60) {
    return relativeTimeFormatter.format(elapsedSeconds, 'second');
  }

  const elapsedMinutes = Math.round(elapsedSeconds / 60);
  if (Math.abs(elapsedMinutes) < 60) {
    return relativeTimeFormatter.format(elapsedMinutes, 'minute');
  }

  const elapsedHours = Math.round(elapsedMinutes / 60);
  if (Math.abs(elapsedHours) < 24) {
    return relativeTimeFormatter.format(elapsedHours, 'hour');
  }

  const elapsedDays = Math.round(elapsedHours / 24);
  if (Math.abs(elapsedDays) < 7) {
    return relativeTimeFormatter.format(elapsedDays, 'day');
  }

  const elapsedWeeks = Math.round(elapsedDays / 7);
  if (Math.abs(elapsedWeeks) < 5) {
    return relativeTimeFormatter.format(elapsedWeeks, 'week');
  }

  const elapsedMonths = Math.round(elapsedDays / 30);
  if (Math.abs(elapsedMonths) < 12) {
    return relativeTimeFormatter.format(elapsedMonths, 'month');
  }

  const elapsedYears = Math.round(elapsedDays / 365);
  return relativeTimeFormatter.format(elapsedYears, 'year');
}

export function getNotificationLevelLabel(level: NotificationLevel) {
  switch (level) {
    case 'success':
      return 'Success';
    case 'warning':
      return 'Warning';
    case 'error':
      return 'Error';
    default:
      return 'Info';
  }
}

export function getNotificationLevelIcon(level: NotificationLevel): ReactNode {
  switch (level) {
    case 'success':
      return <CheckCircleOutlined />;
    case 'warning':
      return <ExclamationCircleOutlined />;
    case 'error':
      return <CloseCircleOutlined />;
    default:
      return <InfoCircleOutlined />;
  }
}
