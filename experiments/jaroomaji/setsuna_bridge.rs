//! Build as a cdylib in the pinned Setsuna workspace (see SETSUNA.md).
use setsuna_artifact::{CtcNatManifest, DecodeDefaults};
use setsuna_engine::{ConversionRequest, EngineSession};
use std::{
    ffi::{c_char, c_int, c_void, CStr, CString},
    panic::{catch_unwind, AssertUnwindSafe},
    path::Path,
    ptr,
    sync::{atomic::{AtomicBool, Ordering}, mpsc, Arc, Mutex},
    collections::VecDeque,
    thread,
    time::{Duration, Instant},
};

const WAIT: Duration = Duration::from_millis(15);
const COMPLETED_LIMIT: usize = 8;

// Experimental process-local override. Keep headroom for the Rime/Lua path.
fn worker_wait(raw: Option<&str>) -> Duration {
    raw.and_then(|s| s.parse::<u64>().ok())
        .filter(|ms| (15..=18).contains(ms))
        .map(Duration::from_millis)
        .unwrap_or(WAIT)
}
struct Job {
    reading: String,
    context: String,
    expires: Instant,
    reply: mpsc::Sender<Vec<String>>,
}

#[derive(Clone)]
struct Completed { reading: String, context: String, output: Vec<String> }

pub struct Worker {
    tx: Option<mpsc::Sender<Job>>,
    busy: Arc<AtomicBool>,
    thread: Option<thread::JoinHandle<()>>,
    completed: Arc<Mutex<VecDeque<Completed>>>,
    trace: bool,
    wait: Duration,
}

// Sandbox only. No readings, candidates, or committed context go to stderr.
fn trace_event(enabled: bool, event: &str) {
    if enabled { eprintln!("jp-worker\t{event}"); }
}

impl Worker {
    fn spawn(mut decode: impl FnMut(&str, &str) -> Vec<String> + Send + 'static) -> Option<Self> {
        let (tx, rx) = mpsc::channel::<Job>();
        let busy = Arc::new(AtomicBool::new(false));
        let running = Arc::clone(&busy);
        let completed = Arc::new(Mutex::new(VecDeque::<Completed>::with_capacity(COMPLETED_LIMIT)));
        let cache = Arc::clone(&completed);
        let trace = std::env::var("RIME_SETSUNA_TRACE").as_deref() == Ok("1");
        let handle = thread::Builder::new().name("jp-setsuna".into()).spawn(move || {
            while let Ok(job) = rx.recv() {
                let output = if Instant::now() < job.expires {
                    catch_unwind(AssertUnwindSafe(|| decode(&job.reading, &job.context)))
                } else {
                    trace_event(trace, "expired-before-start");
                    Ok(Vec::new())
                };
                match output {
                    Ok(output) => {
                        if !output.is_empty() {
                            if let Ok(mut slot) = cache.lock() {
                                slot.retain(|done| done.reading != job.reading || done.context != job.context);
                                slot.push_front(Completed { reading: job.reading, context: job.context, output: output.clone() });
                                slot.truncate(COMPLETED_LIMIT);
                            }
                            if Instant::now() >= job.expires { trace_event(trace, "late-result"); }
                        } else {
                            trace_event(trace, "empty-result");
                        }
                        running.store(false, Ordering::Release);
                        let _ = job.reply.send(output);
                    }
                    // Don't reuse a session after a panic partway through inference.
                    Err(_) => { running.store(false, Ordering::Release); break; }
                }
            }
        }).ok()?;
        let wait = worker_wait(std::env::var("RIME_SETSUNA_WAIT_MS").ok().as_deref());
        Some(Self { tx: Some(tx), busy, thread: Some(handle), completed, trace, wait })
    }

    fn cached(&self, reading: &str, context: &str) -> Option<Vec<String>> {
        let slot = self.completed.try_lock().ok()?;
        slot.iter().find(|done| done.reading == reading && done.context == context)
            .map(|done| done.output.clone())
    }

    fn convert(&self, reading: &str, context: &str, wait: Duration) -> Option<Vec<String>> {
        if let Some(hit) = self.cached(reading, context) { return Some(hit); }
        let expires = Instant::now() + wait;
        if self.busy.swap(true, Ordering::AcqRel) {
            trace_event(self.trace, "busy-skip");
            return None;
        }
        let (reply, response) = mpsc::channel();
        if self.tx.as_ref()?.send(Job { reading: reading.to_owned(), context: context.to_owned(), expires, reply }).is_err() {
            self.busy.store(false, Ordering::Release);
            return None;
        }
        // Each job has its own channel; cache access also requires exact reading and context.
        match response.recv_timeout(expires.saturating_duration_since(Instant::now())) {
            Ok(output) if Instant::now() < expires => {
                trace_event(self.trace, "reply");
                Some(output)
            }
            Ok(_) | Err(mpsc::RecvTimeoutError::Timeout) => {
                trace_event(self.trace, "deadline");
                None
            }
            Err(mpsc::RecvTimeoutError::Disconnected) => {
                trace_event(self.trace, "disconnected");
                None
            }
        }
    }
}

impl Drop for Worker {
    fn drop(&mut self) {
        // Shut down before Lua unloads the native library. This may wait for an
        // in-flight inference at schema/VM teardown, never on the per-key path.
        drop(self.tx.take());
        if let Some(handle) = self.thread.take() { let _ = handle.join(); }
    }
}

// Lua owns the handle; UTF-8 strings only, callbacks stay on the Lua thread.
#[no_mangle]
pub unsafe extern "C" fn jp_decoder_open(path: *const c_char) -> *mut Worker {
    catch_unwind(|| {
        if path.is_null() { return None; }
        let path = CStr::from_ptr(path).to_str().ok()?;
        let manifest = CtcNatManifest::load(Path::new(path)).ok()?;
        let mut session = EngineSession::from_manifest(&manifest, &DecodeDefaults::default()).ok()?;
        let worker = Worker::spawn(move |reading, context| {
            session.convert(ConversionRequest { reading, context, continue_beam: 0 })
                .map(|r| r.candidates.into_iter().take(6).map(|c| c.text).collect())
                .unwrap_or_default()
        })?;
        Some(Box::into_raw(Box::new(worker)))
    }).ok().flatten().unwrap_or(ptr::null_mut())
}

#[no_mangle]
pub unsafe extern "C" fn jp_decoder_close(worker: *mut Worker) {
    if !worker.is_null() { drop(Box::from_raw(worker)); }
}

#[no_mangle]
pub unsafe extern "C" fn jp_decoder_convert_with_context(worker: *mut Worker, reading: *const c_char, context: *const c_char,
    emit: extern "C" fn(*const c_char, *mut c_void), data: *mut c_void) -> c_int {
    convert_impl(worker, reading, context, emit, data, false)
}

#[no_mangle]
pub unsafe extern "C" fn jp_decoder_poll(worker: *mut Worker, reading: *const c_char, context: *const c_char,
    emit: extern "C" fn(*const c_char, *mut c_void), data: *mut c_void) -> c_int {
    convert_impl(worker, reading, context, emit, data, true)
}

unsafe fn convert_impl(worker: *mut Worker, reading: *const c_char, context: *const c_char,
    emit: extern "C" fn(*const c_char, *mut c_void), data: *mut c_void, poll: bool) -> c_int {
    catch_unwind(AssertUnwindSafe(|| {
        if worker.is_null() || reading.is_null() || context.is_null() { return 0; }
        let Ok(reading) = CStr::from_ptr(reading).to_str() else { return 0; };
        if reading.is_empty() || reading.chars().count() > 96 || !reading.chars().all(|c| ('ぁ'..='ゖ').contains(&c) || c == 'ー') { return 0; }
        let Ok(context) = CStr::from_ptr(context).to_str() else { return 0; };
        if context.len() > 192 { return 0; }
        let worker = &*worker;
        let result = if poll { worker.cached(reading, context) } else { worker.convert(reading, context, worker.wait) };
        let Some(entries) = result else { return 0; };
        for entry in entries {
            if let Ok(text) = CString::new(entry) { emit(text.as_ptr(), data); }
        }
        1
    })).unwrap_or(0)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn deadline_skips_busy_worker_and_discards_late_result() {
        let (release, hold) = mpsc::channel();
        let (started, did_start) = mpsc::channel();
        let worker = Worker::spawn(move |reading, context| {
            if reading == "slow" {
                started.send(()).unwrap();
                hold.recv().unwrap();
            }
            vec![format!("{context}{reading}")]
        }).unwrap();
        let start = Instant::now();
        assert_eq!(worker.convert("slow", "old:", WAIT), None);
        assert!(start.elapsed() < Duration::from_millis(200));
        did_start.recv_timeout(Duration::from_secs(1)).unwrap();
        assert_eq!(worker.convert("skipped", "", WAIT), None);
        release.send(()).unwrap();
        let deadline = Instant::now() + Duration::from_secs(1);
        while worker.busy.load(Ordering::Acquire) && Instant::now() < deadline { thread::yield_now(); }
        assert_eq!(worker.cached("slow", "old:"), Some(vec!["old:slow".into()]));
        assert_eq!(worker.cached("slow", "new:"), None);
        assert_eq!(worker.cached("fresh", "old:"), None);
        assert_eq!(worker.convert("fresh", "new:", Duration::from_secs(1)), Some(vec!["new:fresh".into()]));
        // With a deque, old entries survive until capacity is exceeded; a single "fresh"
        // push does NOT evict "slow"; just check context isolation is preserved.
        assert_eq!(worker.cached("slow", "new:"), None);
    }

    #[test]
    fn experimental_wait_is_bounded() {
        for raw in [None, Some(""), Some("19"), Some("14"), Some("-1"), Some("NaN")] {
            assert_eq!(worker_wait(raw), WAIT);
        }
        assert_eq!(worker_wait(Some("18")), Duration::from_millis(18));
    }

    #[test]
    fn completed_cache_keeps_multiple_exact_results_without_crossing_context() {
        let worker = Worker::spawn(|reading, context| vec![format!("{context}{reading}")]).unwrap();
        for i in 0..COMPLETED_LIMIT + 2 {
            let reading = format!("r{i}");
            assert_eq!(worker.convert(&reading, "", Duration::from_secs(1)), Some(vec![reading.clone()]));
        }
        assert_eq!(worker.cached("r0", ""), None);
        assert_eq!(worker.cached("r2", ""), Some(vec!["r2".into()]));
        assert_eq!(worker.cached("r9", "other"), None);
    }

    #[test]
    fn worker_exits_after_handle_drop() {
        let (exit, finished) = mpsc::channel::<()>();
        let worker = Worker::spawn(move |_, _| { let _ = &exit; Vec::new() }).unwrap();
        drop(worker);
        assert!(matches!(finished.recv_timeout(Duration::from_secs(1)), Err(mpsc::RecvTimeoutError::Disconnected)));
    }
}
