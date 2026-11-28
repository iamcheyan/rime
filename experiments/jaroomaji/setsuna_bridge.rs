//! Build as a cdylib in the pinned Setsuna workspace (see SETSUNA.md).
use setsuna_artifact::{CtcNatManifest, DecodeDefaults};
use setsuna_engine::{ConversionRequest, EngineSession};
use std::{ffi::{c_char, c_int, CStr, CString}, panic::{catch_unwind, AssertUnwindSafe}, path::Path, ptr};

// Keep Lua out of the Rust ABI. All strings crossing it are UTF-8, NUL terminated.
#[no_mangle]
pub unsafe extern "C" fn jp_decoder_open(path: *const c_char) -> *mut EngineSession {
    catch_unwind(|| {
        let path = CStr::from_ptr(path).to_str().ok()?;
        let manifest = CtcNatManifest::load(Path::new(path)).ok()?;
        EngineSession::from_manifest(&manifest, &DecodeDefaults::default()).ok().map(|s| Box::into_raw(Box::new(s)))
    }).ok().flatten().unwrap_or(ptr::null_mut())
}

#[no_mangle]
pub unsafe extern "C" fn jp_decoder_close(session: *mut EngineSession) {
    if !session.is_null() { drop(Box::from_raw(session)); }
}

#[no_mangle]
pub unsafe extern "C" fn jp_decoder_convert(session: *mut EngineSession, reading: *const c_char,
    emit: extern "C" fn(*const c_char, *mut std::ffi::c_void), data: *mut std::ffi::c_void) -> c_int {
    catch_unwind(AssertUnwindSafe(|| {
        let Ok(reading) = CStr::from_ptr(reading).to_str() else { return 0; };
        if reading.is_empty() || reading.chars().count() > 96 || !reading.chars().all(|c| ('ぁ'..='ゖ').contains(&c) || c == 'ー') { return 0; }
        let Ok(result) = (*session).convert(ConversionRequest {reading, context: "", continue_beam: 0}) else { return 0; };
        for entry in result.candidates.iter().take(6) {
            if let Ok(text) = CString::new(entry.text.as_bytes()) { emit(text.as_ptr(), data); }
        }
        1
    })).unwrap_or(0)
}
