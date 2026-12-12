import { Dialog } from '@rsmm/ui';
import { CircleAlert, CircleCheck, Info, X } from 'lucide-react';
import { createContext, useCallback, useContext, useEffect, useId, useRef, useState } from 'react';
import type { ReactNode } from 'react';
import { useT } from '../lib/i18n-react';
import { ApplyProgressToast } from './apply-progress';
import { Button } from './chrome';
import './notification-surface.css';
import './cli-update-dialog.css';

type ToastTone = 'default' | 'success' | 'error';

const toastIcons = { default: Info, success: CircleCheck, error: CircleAlert };
const toastIconColors = { default: 'text-smoke', success: 'text-gilt', error: 'text-danger' };

interface Toast {
  id: number;
  message: string;
  tone: ToastTone;
}

interface ToastApi {
  push: (message: string, tone?: ToastTone) => void;
}

const ToastContext = createContext<ToastApi | null>(null);

export function useToast(): ToastApi {
  const ctx = useContext(ToastContext);
  if (!ctx) throw new Error('useToast must be used inside <ToastProvider>');
  return ctx;
}

export function ToastProvider({ children }: { children: ReactNode }) {
  const [toasts, setToasts] = useState<Toast[]>([]);
  const idRef = useRef(0);

  const push = useCallback((message: string, tone: ToastTone = 'default') => {
    const id = ++idRef.current;
    setToasts((cur) => [...cur, { id, message, tone }]);
    setTimeout(() => {
      setToasts((cur) => cur.filter((t) => t.id !== id));
    }, 4000);
  }, []);

  return (
    <ToastContext.Provider value={{ push }}>
      {children}
      <div className="toast-viewport pointer-events-none fixed z-[60] flex flex-col gap-2">
        <div aria-live="polite" aria-atomic="true" className="contents">
          {toasts.map((toast) => {
            const Icon = toastIcons[toast.tone];
            return (
              <div
                key={toast.id}
                className="toast-card notification-surface grimoire-card grimoire-card--raised pointer-events-auto flex w-full items-center gap-3 p-4"
              >
                <Icon className={`h-5 w-5 shrink-0 ${toastIconColors[toast.tone]}`} aria-hidden />
                <div className="min-w-0 flex-1 break-words font-medium leading-5 text-parchment">
                  {toast.message}
                </div>
              </div>
            );
          })}
        </div>
        <ApplyProgressToast />
      </div>
    </ToastContext.Provider>
  );
}

interface PromptOptions {
  title: string;
  label?: string;
  initialValue?: string;
  placeholder?: string;
  submitLabel?: string;
  multiline?: boolean;
}

interface ConfirmOptions {
  title: string;
  body?: string;
  confirmLabel?: string;
  /** Label for the button that resolves false (default "Cancel"). */
  cancelLabel?: string;
  destructive?: boolean;
  /** Opt in to the update popup's surface without restyling other dialogs. */
  appearance?: 'notification';
}

interface DialogApi {
  prompt: (opts: PromptOptions) => Promise<string | null>;
  confirm: (opts: ConfirmOptions) => Promise<boolean>;
}

const DialogContext = createContext<DialogApi | null>(null);

export function useDialog(): DialogApi {
  const ctx = useContext(DialogContext);
  if (!ctx) throw new Error('useDialog must be used inside <DialogProvider>');
  return ctx;
}

type DialogState =
  | { kind: 'prompt'; opts: PromptOptions; resolve: (v: string | null) => void }
  | { kind: 'confirm'; opts: ConfirmOptions; resolve: (v: boolean) => void }
  | null;

export function DialogProvider({ children }: { children: ReactNode }) {
  const [state, setState] = useState<DialogState>(null);

  const api: DialogApi = {
    prompt: (opts) => new Promise((resolve) => setState({ kind: 'prompt', opts, resolve })),
    confirm: (opts) => new Promise((resolve) => setState({ kind: 'confirm', opts, resolve })),
  };

  return (
    <DialogContext.Provider value={api}>
      {children}
      {state ? <DialogModal state={state} onClose={() => setState(null)} /> : null}
    </DialogContext.Provider>
  );
}

function DialogModal({
  state,
  onClose,
}: {
  state: Exclude<DialogState, null>;
  onClose: () => void;
}) {
  const t = useT();
  const isPrompt = state.kind === 'prompt';
  const [value, setValue] = useState(isPrompt ? (state.opts.initialValue ?? '') : '');
  const inputRef = useRef<HTMLInputElement>(null);
  const textareaRef = useRef<HTMLTextAreaElement>(null);
  const cancelBtnRef = useRef<HTMLButtonElement>(null);
  const titleId = useId();
  const bodyId = useId();
  const confirmBtnRef = useRef<HTMLButtonElement>(null);
  const fieldId = useId();
  const multiline = state.kind === 'prompt' && state.opts.multiline;
  const fieldRef = multiline ? textareaRef : inputRef;

  // biome-ignore lint/correctness/useExhaustiveDependencies: select once, on open — re-running on a new ref would wipe a selection the user just made
  useEffect(() => {
    if (isPrompt) fieldRef.current?.select();
  }, []);

  function commit() {
    if (state.kind === 'prompt') state.resolve(value);
    else state.resolve(true);
    onClose();
  }

  function cancel() {
    if (state.kind === 'prompt') state.resolve(null);
    else state.resolve(false);
    onClose();
  }

  const opts = state.opts;
  const notification = state.kind === 'confirm' && state.opts.appearance === 'notification';

  return (
    <Dialog
      overlay
      onDismiss={cancel}
      initialFocusRef={isPrompt ? fieldRef : state.opts.destructive ? cancelBtnRef : confirmBtnRef}
      aria-labelledby={titleId}
      aria-describedby={state.kind === 'confirm' && state.opts.body ? bodyId : undefined}
      className="fixed inset-0 z-[70] flex items-center justify-center p-4 animate-fade-in"
      onKeyDown={(e) => {
        if (
          e.key === 'Enter' &&
          isPrompt &&
          !multiline &&
          e.target === inputRef.current &&
          !e.nativeEvent.isComposing
        ) {
          e.preventDefault();
          commit();
        }
      }}
    >
      <div className="absolute inset-0 bg-pitch/80" onClick={cancel} />
      <div
        className={
          notification
            ? 'cli-update-dialog notification-surface grimoire-card grimoire-card--raised relative max-h-[calc(100dvh-2rem)] w-[min(560px,100%)] overflow-y-auto p-6'
            : 'grimoire-card grimoire-card--raised relative max-h-[calc(100dvh-2rem)] w-[min(480px,92vw)] overflow-y-auto p-5'
        }
      >
        <div className={notification ? 'flex items-start justify-between gap-4' : undefined}>
          <h3
            id={titleId}
            className={`font-fraktur text-parchment ${notification ? 'text-2xl' : 'text-xl'}`}
          >
            {opts.title}
          </h3>
          {notification ? (
            <button
              type="button"
              aria-label={t('Close')}
              onClick={cancel}
              className="-mr-1 -mt-1 flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-parchment/85 text-oxblood transition-colors hover:bg-parchment"
            >
              <X className="h-5 w-5" aria-hidden />
            </button>
          ) : null}
        </div>
        {state.kind === 'confirm' && state.opts.body ? (
          <p
            id={bodyId}
            className={
              notification
                ? 'mt-3 whitespace-pre-line font-serif-italic text-base leading-relaxed text-parchment'
                : 'whitespace-pre-line font-serif-italic text-ash mt-2'
            }
          >
            {state.opts.body}
          </p>
        ) : null}
        {state.kind === 'prompt' ? (
          <div className="mt-3">
            {state.opts.label ? (
              <label htmlFor={fieldId} className="font-mono mb-1 block text-ash">
                {state.opts.label}
              </label>
            ) : null}
            {state.opts.multiline ? (
              <textarea
                id={fieldId}
                aria-label={state.opts.label ? undefined : opts.title}
                ref={textareaRef}
                value={value}
                onChange={(e) => setValue(e.target.value)}
                placeholder={state.opts.placeholder}
                rows={4}
                className="field-grim font-mono w-full resize-none p-3"
              />
            ) : (
              <input
                id={fieldId}
                aria-label={state.opts.label ? undefined : opts.title}
                ref={inputRef}
                value={value}
                onChange={(e) => setValue(e.target.value)}
                placeholder={state.opts.placeholder}
                className="field-grim font-mono w-full"
              />
            )}
          </div>
        ) : null}
        <div
          className={
            notification ? 'mt-6 flex flex-wrap justify-end gap-3' : 'mt-5 flex justify-end gap-2'
          }
        >
          <Button
            type="button"
            size={notification ? 'md' : 'sm'}
            className={notification ? 'cli-update-dialog__defer' : undefined}
            ref={cancelBtnRef}
            onClick={cancel}
          >
            {(state.kind === 'confirm' && state.opts.cancelLabel) || t('Cancel')}
          </Button>
          <Button
            type="button"
            size={notification ? 'md' : 'sm'}
            variant="primary"
            ref={confirmBtnRef}
            onClick={commit}
          >
            {/* Caller-supplied labels arrive already translated — the call
                sites hold a `t` of their own. Only the default is ours. */}
            {state.kind === 'prompt'
              ? (state.opts.submitLabel ?? t('OK'))
              : (state.opts.confirmLabel ?? t('OK'))}
          </Button>
        </div>
      </div>
    </Dialog>
  );
}
