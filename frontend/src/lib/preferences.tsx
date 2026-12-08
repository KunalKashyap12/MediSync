import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useState,
  type ReactNode,
} from "react";

export type DateFormatOption = "YYYY-MM-DD" | "DD/MM/YYYY";
export type TextSizeOption = "default" | "large";

export interface UiPreferences {
  advancedMode: boolean;
  aiExplanations: boolean;
  currencySymbol: string;
  dateFormat: DateFormatOption;
  criticalNotifications: boolean;
  textSize: TextSizeOption;
}

const DEFAULT_PREFS: UiPreferences = {
  advancedMode: false,
  aiExplanations: true,
  currencySymbol: (import.meta.env.VITE_CURRENCY_SYMBOL as string | undefined) || "₹",
  dateFormat: "YYYY-MM-DD",
  criticalNotifications: true,
  textSize: "default",
};

const STORAGE_KEY = "medisync_ui_prefs_v4";
const TEXT_SIZE_BY_USER_KEY = "medisync_text_size_by_user_v1";

function loadTextSizeMap(): Record<string, TextSizeOption> {
  try {
    const raw = localStorage.getItem(TEXT_SIZE_BY_USER_KEY);
    return raw ? (JSON.parse(raw) as Record<string, TextSizeOption>) : {};
  } catch {
    return {};
  }
}

interface PrefsContextValue {
  prefs: UiPreferences;
  updatePrefs: (patch: Partial<UiPreferences>) => void;
  setActiveUserKey: (userKey: string | null) => void;
}

const PrefsContext = createContext<PrefsContextValue | null>(null);

export function PreferencesProvider({ children }: { children: ReactNode }) {
  const [activeUserKey, setActiveUserKeyState] = useState<string>("anonymous");
  const [prefs, setPrefs] = useState<UiPreferences>(() => {
    try {
      const raw = localStorage.getItem(STORAGE_KEY);
      const parsed = raw ? (JSON.parse(raw) as Partial<UiPreferences>) : {};
      return { ...DEFAULT_PREFS, ...parsed };
    } catch {
      return DEFAULT_PREFS;
    }
  });

  const setActiveUserKey = useCallback((userKey: string | null) => {
    const key = userKey || "anonymous";
    setActiveUserKeyState(key);
    const byUser = loadTextSizeMap();
    const userTextSize: TextSizeOption = byUser[key] === "large" ? "large" : "default";
    setPrefs((prev) =>
      prev.textSize === userTextSize ? prev : { ...prev, textSize: userTextSize }
    );
  }, []);

  useEffect(() => {
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(prefs));
      const byUser = loadTextSizeMap();
      byUser[activeUserKey] = prefs.textSize;
      localStorage.setItem(TEXT_SIZE_BY_USER_KEY, JSON.stringify(byUser));
    } catch {
      // ignore storage errors
    }
    document.documentElement.classList.remove("dark");
    document.documentElement.style.fontSize =
      prefs.textSize === "large" ? "18px" : "16px";
  }, [prefs, activeUserKey]);

  const updatePrefs = useCallback(
    (patch: Partial<UiPreferences>) =>
      setPrefs((prev) => ({ ...prev, ...patch })),
    []
  );

  return (
    <PrefsContext.Provider value={{ prefs, updatePrefs, setActiveUserKey }}>
      {children}
    </PrefsContext.Provider>
  );
}

// eslint-disable-next-line react-refresh/only-export-components
export function usePreferences(): PrefsContextValue {
  const ctx = useContext(PrefsContext);
  if (!ctx) {
    throw new Error("usePreferences must be used within PreferencesProvider");
  }
  return ctx;
}
