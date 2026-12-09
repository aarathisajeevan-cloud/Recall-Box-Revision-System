"""Thread-safe async task helper for CustomTkinter widgets."""

import queue
import threading


def run_async(widget, task_fn, on_done):
    """Execute task_fn in a background thread and deliver its result on the Tk main thread."""
    result_queue = queue.Queue(maxsize=1)

    def _worker():
        try:
            result_queue.put((True, task_fn()))
        except Exception as exc:
            result_queue.put((False, exc))

    def _poll():
        try:
            if not widget.winfo_exists():
                return
        except Exception:
            return
        try:
            ok, payload = result_queue.get_nowait()
        except queue.Empty:
            widget.after(25, _poll)
            return

        if ok:
            on_done(payload)
        else:
            raise payload

    threading.Thread(target=_worker, daemon=True).start()
    widget.after(25, _poll)
