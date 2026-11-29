//! Isolated Windows primitive harness; no service, installation, or access session.
//! Compile the exact production ACL, DPAPI, validation and storage source files, without pulling in
//! the audio/video/Flutter engine. The platform boundary below is a real
//! current-process SID query, not a mock; the application's distinct platform
//! implementation is still tested by the full build.
#![cfg(windows)]
#![allow(dead_code)]

#[path = "../../../../src/remote_tls/acl.rs"]
mod acl;
#[path = "../../../../src/remote_tls/identity.rs"]
mod identity;
#[path = "../../../../src/remote_tls/credentials.rs"]
mod credentials;
#[path = "../../../../src/remote_tls/store.rs"]
mod store;
use credentials::tls_config;

mod platform {
    use std::{io, mem, ptr};
    use winapi::{
        shared::ntdef::HANDLE,
        um::{
            handleapi::CloseHandle,
            processthreadsapi::{GetCurrentProcess, OpenProcessToken},
            securitybaseapi::{GetTokenInformation, IsValidSid, IsWellKnownSid},
            winnt::{TOKEN_QUERY, TOKEN_USER, TokenUser, WinLocalSystemSid},
        },
    };

    struct Token(HANDLE);
    impl Drop for Token {
        fn drop(&mut self) {
            unsafe { CloseHandle(self.0); }
        }
    }

    pub fn is_process_running_as_system(pid: u32) -> io::Result<bool> {
        if pid != std::process::id() {
            return Err(io::Error::new(io::ErrorKind::InvalidInput, "current process only"));
        }
        let mut token = ptr::null_mut();
        if unsafe { OpenProcessToken(GetCurrentProcess(), TOKEN_QUERY, &mut token) } == 0 {
            return Err(io::Error::last_os_error());
        }
        let token = Token(token);
        let mut buf = [0usize; 128]; // aligned and bounded for TOKEN_USER + SID
        let mut size = 0u32;
        if unsafe {
            GetTokenInformation(token.0, TokenUser, buf.as_mut_ptr().cast(),
                mem::size_of_val(&buf) as u32, &mut size)
        } == 0 {
            return Err(io::Error::last_os_error());
        }
        if (size as usize) < mem::size_of::<TOKEN_USER>() {
            return Err(io::Error::new(io::ErrorKind::InvalidData, "short token user"));
        }
        let user = unsafe { &*buf.as_ptr().cast::<TOKEN_USER>() };
        if user.User.Sid.is_null() || unsafe { IsValidSid(user.User.Sid) } == 0 {
            return Err(io::Error::new(io::ErrorKind::InvalidData, "invalid token SID"));
        }
        Ok(unsafe { IsWellKnownSid(user.User.Sid, WinLocalSystemSid) } != 0)
    }
}
