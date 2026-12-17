import { useEffect, useRef } from "react";
import { t } from "../../i18n";
import "./chartDraftDialog.css";

export function ChartDraftDialog({
  close,
  discard,
  send,
  saving,
  canSend,
  error,
}: {
  close: () => void;
  discard: () => void;
  send: () => void;
  saving: boolean;
  canSend: boolean;
  error: string;
}) {
  const dialog = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const element = dialog.current!;
    element.showModal();
    return () => element.close();
  }, []);
  return (
    <dialog
      ref={dialog}
      className="modal panel chart-draft-dialog"
      role="alertdialog"
      aria-modal="true"
      aria-labelledby="chart-draft-title"
      aria-describedby="chart-draft-description"
      onCancel={(event) => {
        event.preventDefault();
        close();
      }}
      onClick={(event) => {
        if (event.target === event.currentTarget) close();
      }}
    >
      <section>
        <h2 id="chart-draft-title">{t("Unsaved chart changes")}</h2>
        <p id="chart-draft-description">
          {t(
            "Send the current chart or collection to the selected dashboard before continuing?",
          )}
        </p>
        {error && <p role="alert">{error}</p>}
        <div className="button-row">
          <button
            type="button"
            className="button primary"
            autoFocus
            onClick={close}
          >
            {t("Keep editing")}
          </button>
          <button
            type="button"
            className="button"
            disabled={saving}
            onClick={discard}
          >
            {t("Discard changes")}
          </button>
          <button
            type="button"
            className="button"
            disabled={!canSend || saving}
            onClick={send}
          >
            {t("Send to dashboard")}
          </button>
        </div>
      </section>
    </dialog>
  );
}
