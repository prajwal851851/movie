const STORAGE_PREFIX = 'streammux_watch_feedback_day';

function todayKey(): string {
    const d = new Date();
    const m = String(d.getMonth() + 1).padStart(2, '0');
    const day = String(d.getDate()).padStart(2, '0');
    return `${d.getFullYear()}-${m}-${day}`;
}

function storageKey(userId?: number | null): string {
    const id = userId != null ? String(userId) : 'guest';
    return `${STORAGE_PREFIX}_${id}`;
}

/** True if this user (or guest browser) already saw the watch feedback today. */
export function wasWatchFeedbackShownToday(userId?: number | null): boolean {
    try {
        return localStorage.getItem(storageKey(userId)) === todayKey();
    } catch {
        return false;
    }
}

/** Remember that the watch feedback was shown today for this user/guest. */
export function markWatchFeedbackShownToday(userId?: number | null): void {
    try {
        localStorage.setItem(storageKey(userId), todayKey());
    } catch {
        /* private browsing / quota */
    }
}
