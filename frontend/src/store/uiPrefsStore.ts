// ============================================================================
// UI Preferences Store (Zustand + Versioned LocalStorage)
// Follows: zustand-store-ts, react-state-management, design-theme-guide
// ============================================================================

import { create } from 'zustand';
import { persist, createJSONStorage } from 'zustand/middleware';
import { UserMode } from '../types';

export type AppTheme = 'dark' | 'light';

export interface BeforeInstallPromptEvent {
  readonly platforms?: string[];
  readonly userChoice: Promise<{
    outcome: 'accepted' | 'dismissed' | string;
    platform?: string;
  }>;
  prompt: () => Promise<void> | void;
}

function isBeforeInstallPromptEvent(event: Event): event is Event & BeforeInstallPromptEvent {
  return (
    'prompt' in event &&
    typeof (event as { prompt?: unknown }).prompt === 'function' &&
    'userChoice' in event
  );
}

export interface UiPrefsState {
  theme: AppTheme;
  userMode: UserMode;
  sourcesCollapsed: boolean;
  studioCollapsed: boolean;
  selectedModel: string;
  selectedProvider: string;
  isInstallable: boolean;
  installPromptEvent: BeforeInstallPromptEvent | null;

  // Actions
  setTheme: (theme: AppTheme) => void;
  toggleTheme: () => void;
  setUserMode: (mode: UserMode) => void;
  toggleUserMode: () => void;
  setSourcesCollapsed: (collapsed: boolean) => void;
  toggleSourcesCollapsed: () => void;
  setStudioCollapsed: (collapsed: boolean) => void;
  toggleStudioCollapsed: () => void;
  setSelectedModel: (model: string, provider?: string) => void;
  setInstallPromptEvent: (event: BeforeInstallPromptEvent | null) => void;
  promptInstall: () => Promise<boolean>;
}

export const useUiPrefsStore = create<UiPrefsState>()(
  persist(
    (set, get) => ({
      theme: 'dark',
      userMode: 'simple',
      sourcesCollapsed: false,
      studioCollapsed: false,
      selectedModel: 'gemini-1.5-flash',
      selectedProvider: 'gemini',
      isInstallable: false,
      installPromptEvent: null,

      setTheme: (theme: AppTheme) => {
        document.documentElement.setAttribute('data-theme', theme);
        set({ theme });
      },

      toggleTheme: () => {
        const nextTheme: AppTheme = get().theme === 'dark' ? 'light' : 'dark';
        document.documentElement.setAttribute('data-theme', nextTheme);
        set({ theme: nextTheme });
      },

      setUserMode: (userMode: UserMode) => set({ userMode }),

      toggleUserMode: () =>
        set((state) => ({ userMode: state.userMode === 'simple' ? 'scholar' : 'simple' })),

      setSourcesCollapsed: (collapsed: boolean) => set({ sourcesCollapsed: collapsed }),

      toggleSourcesCollapsed: () => set((state) => ({ sourcesCollapsed: !state.sourcesCollapsed })),

      setStudioCollapsed: (collapsed: boolean) => set({ studioCollapsed: collapsed }),

      toggleStudioCollapsed: () => set((state) => ({ studioCollapsed: !state.studioCollapsed })),

      setSelectedModel: (model: string, provider?: string) =>
        set((state) => ({
          selectedModel: model,
          selectedProvider: provider || state.selectedProvider
        })),

      setInstallPromptEvent: (event: BeforeInstallPromptEvent | null) =>
        set({ installPromptEvent: event, isInstallable: Boolean(event) }),

      promptInstall: async () => {
        const promptEvent = get().installPromptEvent;
        if (!promptEvent) return false;
        try {
          promptEvent.prompt();
          const choice = await promptEvent.userChoice;
          if (choice?.outcome === 'accepted') {
            set({ installPromptEvent: null, isInstallable: false });
            return true;
          }
        } catch {
          // ignore prompt error
        }
        return false;
      }
    }),
    {
      name: 'notebooklm_ui_prefs',
      version: 3,
      storage: createJSONStorage(() => localStorage),
      partialize: (state) => ({
        theme: state.theme,
        userMode: state.userMode,
        sourcesCollapsed: state.sourcesCollapsed,
        studioCollapsed: state.studioCollapsed,
        selectedModel: state.selectedModel,
        selectedProvider: state.selectedProvider
      }),
      migrate: (persistedState: unknown, version: number) => {
        const state = (persistedState || {}) as Partial<UiPrefsState>;
        return {
          ...state,
          theme: state.theme === 'light' ? 'light' : 'dark',
          userMode: state.userMode === 'scholar' ? 'scholar' : 'simple',
          sourcesCollapsed: Boolean(state.sourcesCollapsed),
          studioCollapsed: Boolean(state.studioCollapsed),
          selectedModel: state.selectedModel || 'gemini-1.5-flash',
          selectedProvider: state.selectedProvider || 'gemini',
          isInstallable: false,
          installPromptEvent: null
        } as UiPrefsState;
      },
      onRehydrateStorage: () => (state) => {
        if (state?.theme) {
          document.documentElement.setAttribute('data-theme', state.theme);
        }
      }
    }
  )
);

// Global beforeinstallprompt listener
if (typeof window !== 'undefined') {
  window.addEventListener('beforeinstallprompt', (e: Event) => {
    e.preventDefault();
    if (isBeforeInstallPromptEvent(e)) {
      useUiPrefsStore.getState().setInstallPromptEvent(e);
    }
  });
}

