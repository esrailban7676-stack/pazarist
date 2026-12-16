/**
 * Pazarist Arama ve Filtreleme Debounce + AbortController Yardımcıları (JavaScript ES2023+)
 *
 * - Proje kuralı gereği arama/filtreleme girdilerinde en az 300 ms debounce uygulanır.
 * - Eşzamanlı/ardışık arama isteklerinde önceki bekleyen HTTP isteği AbortController ile iptal edilir.
 */

export const MIN_SEARCH_DEBOUNCE_MS = 300;

/**
 * Verilen fonksiyonu en az `minDelayMs` (varsayılan 0) olacak şekilde gecikmeli (debounced) sarar.
 *
 * @template {(...args: any[]) => any} T
 * @param {T} fn
 * @param {number} [delayMs=MIN_SEARCH_DEBOUNCE_MS]
 * @param {{ minDelayMs?: number }} [options]
 */
export function debounce(fn, delayMs = MIN_SEARCH_DEBOUNCE_MS, { minDelayMs = 0 } = {}) {
  if (typeof fn !== "function") {
    throw new TypeError("debounce için geçerli bir fonksiyon verilmelidir.");
  }

  const effectiveDelay = Math.max(
    Number.isFinite(delayMs) ? Math.max(0, delayMs) : MIN_SEARCH_DEBOUNCE_MS,
    Number.isFinite(minDelayMs) ? Math.max(0, minDelayMs) : 0
  );

  let timerId = null;
  let lastArgs = null;
  let lastThis = null;

  function invoke() {
    timerId = null;
    const args = lastArgs;
    const ctx = lastThis;
    lastArgs = null;
    lastThis = null;
    return fn.apply(ctx, args);
  }

  function debounced(...args) {
    lastArgs = args;
    lastThis = this;
    if (timerId !== null) {
      clearTimeout(timerId);
    }
    timerId = setTimeout(invoke, effectiveDelay);
  }

  debounced.cancel = () => {
    if (timerId !== null) {
      clearTimeout(timerId);
      timerId = null;
    }
    lastArgs = null;
    lastThis = null;
  };

  debounced.flush = () => {
    if (timerId === null) {
      return undefined;
    }
    clearTimeout(timerId);
    return invoke();
  };

  debounced.pending = () => timerId !== null;
  debounced.delayMs = effectiveDelay;

  return debounced;
}

/**
 * Arama/filtreleme gibi asenkron istekler için en az 300 ms debounce + AbortController iptal yöneticisi.
 *
 * @template TResult
 * @param {(args: any[], signal: AbortSignal) => Promise<TResult>} taskFn
 * @param {{ delayMs?: number, minDelayMs?: number }} [options]
 */
export function createDebouncedAbortable(
  taskFn,
  { delayMs = MIN_SEARCH_DEBOUNCE_MS, minDelayMs = MIN_SEARCH_DEBOUNCE_MS } = {}
) {
  if (typeof taskFn !== "function") {
    throw new TypeError("createDebouncedAbortable için geçerli bir asenkron görev fonksiyonu verilmelidir.");
  }

  const effectiveDelay = Math.max(
    Number.isFinite(delayMs) ? delayMs : MIN_SEARCH_DEBOUNCE_MS,
    Number.isFinite(minDelayMs) ? minDelayMs : MIN_SEARCH_DEBOUNCE_MS
  );

  let timerId = null;
  let activeController = null;
  let pendingReject = null;
  let requestSeq = 0;

  function abortCurrent(reason = "Yeni arama isteği nedeniyle önceki istek iptal edildi.") {
    if (activeController) {
      activeController.abort(reason);
      activeController = null;
    }
  }

  function createAbortError(message = "İstek yeni bir arama nedeniyle iptal edildi.") {
    const err = new Error(message);
    err.name = "AbortError";
    return err;
  }

  function cancel() {
    requestSeq += 1;
    if (timerId !== null) {
      clearTimeout(timerId);
      timerId = null;
    }
    if (pendingReject) {
      const rejectPrev = pendingReject;
      pendingReject = null;
      rejectPrev(createAbortError());
    }
    abortCurrent("Arama isteği kullanıcı tarafından iptal edildi.");
  }

  function run(...args) {
    requestSeq += 1;
    const currentSeq = requestSeq;

    if (timerId !== null) {
      clearTimeout(timerId);
      timerId = null;
    }
    if (pendingReject) {
      const rejectPrev = pendingReject;
      pendingReject = null;
      rejectPrev(createAbortError());
    }
    abortCurrent();

    return new Promise((resolve, reject) => {
      pendingReject = reject;
      timerId = setTimeout(async () => {
        timerId = null;
        pendingReject = null;

        const controller = new AbortController();
        activeController = controller;

        try {
          const result = await taskFn(args, controller.signal);
          if (currentSeq !== requestSeq || controller.signal.aborted) {
            reject(createAbortError());
            return;
          }
          if (activeController === controller) {
            activeController = null;
          }
          resolve(result);
        } catch (err) {
          if (activeController === controller) {
            activeController = null;
          }
          reject(err);
        }
      }, effectiveDelay);
    });
  }

  return Object.freeze({
    run,
    cancel,
    abortCurrent,
    pending: () => timerId !== null || activeController !== null,
    delayMs: effectiveDelay,
  });
}
