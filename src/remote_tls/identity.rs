//! Windows DPAPI credential envelope candidate. No file IO, service changes,
//! automatic enrolment, or machine-wide decryption scope.
use std::{io, ptr, slice};
use winapi::um::{
    winbase::LocalFree,
    handleapi::CloseHandle,
    processthreadsapi::{GetCurrentThread, OpenThreadToken},
    winnt::TOKEN_QUERY,
    dpapi::{CryptProtectData, CryptUnprotectData, CRYPTPROTECT_UI_FORBIDDEN},
    wincrypt::CRYPT_INTEGER_BLOB,
};
use zeroize::{Zeroize, Zeroizing};

const MAX_SECRET: usize = 64 * 1024;
const MAX_PROTECTED: usize = 128 * 1024;
const ENTROPY: &[u8] = b"Remote.DeviceTLS.PrivateKey.v1";
const USER_STORE_ENTROPY: &[u8] = b"Remote.DeviceTLS.UserBundle.v1";
const SERVICE_STORE_ENTROPY: &[u8] = b"Remote.DeviceTLS.ServiceBundle.v1";

#[derive(Clone, Copy, PartialEq, Eq)]
pub(crate) enum IdentityScope { User, Service }

impl IdentityScope {
    fn entropy(self) -> &'static [u8] {
        match self {
            Self::User => USER_STORE_ENTROPY,
            Self::Service => SERVICE_STORE_ENTROPY,
        }
    }

    /// Check process identity and reject impersonation before DPAPI.
    /// A real integration must additionally validate the storage ACL.
    pub(crate) fn check_process(self) -> io::Result<()> {
        reject_thread_impersonation()?;
        let system = crate::platform::is_process_running_as_system(std::process::id())
            .map_err(|_| io::Error::new(io::ErrorKind::PermissionDenied, "cannot verify process identity"))?;
        if system != (self == Self::Service) {
            return Err(io::Error::new(io::ErrorKind::PermissionDenied, "incorrect identity scope"));
        }
        Ok(())
    }
}

fn reject_thread_impersonation() -> io::Result<()> {
    // No thread token means normal process identity. Any impersonation, or
    // inability to inspect the effective token, is refused rather than guessed.
    let mut token = ptr::null_mut();
    let ok = unsafe { OpenThreadToken(GetCurrentThread(), TOKEN_QUERY, 1, &mut token) };
    if ok != 0 {
        unsafe { CloseHandle(token); }
        return Err(io::Error::new(io::ErrorKind::PermissionDenied, "impersonated thread"));
    }
    let error = io::Error::last_os_error();
    if error.raw_os_error() == Some(1008) { Ok(()) } else { Err(error) } // ERROR_NO_TOKEN
}

pub(crate) fn protect_bundle(scope: IdentityScope, data: &[u8]) -> io::Result<Zeroizing<Vec<u8>>> {
    scope.check_process()?;
    protect_with_entropy(data, scope.entropy())
}

pub(crate) fn unprotect_bundle(scope: IdentityScope, data: &[u8]) -> io::Result<Zeroizing<Vec<u8>>> {
    scope.check_process()?;
    unprotect_with_entropy(data, scope.entropy())
}

fn invalid(message: &'static str) -> io::Error {
    io::Error::new(io::ErrorKind::InvalidData, message)
}

fn blob(data: &mut [u8]) -> CRYPT_INTEGER_BLOB {
    CRYPT_INTEGER_BLOB { cbData: data.len() as u32, pbData: data.as_mut_ptr() }
}

struct Output(CRYPT_INTEGER_BLOB);
impl Output {
    fn new() -> Self {
        Self(CRYPT_INTEGER_BLOB { cbData: 0, pbData: ptr::null_mut() })
    }

    fn copy(&self, max: usize) -> io::Result<Zeroizing<Vec<u8>>> {
        let n = self.0.cbData as usize;
        if self.0.pbData.is_null() || n == 0 || n > max {
            return Err(invalid("invalid DPAPI output"));
        }
        // SAFETY: the successful DPAPI call owns an allocation of cbData bytes.
        Ok(Zeroizing::new(unsafe { slice::from_raw_parts(self.0.pbData, n) }.to_vec()))
    }
}

impl Drop for Output {
    fn drop(&mut self) {
        if !self.0.pbData.is_null() {
            // SAFETY: DPAPI returned LocalAlloc memory, exclusively owned here.
            unsafe {
                slice::from_raw_parts_mut(self.0.pbData, self.0.cbData as usize).zeroize();
                LocalFree(self.0.pbData.cast());
            }
        }
    }
}

/// Same Windows user context only. Explicit caller supplies the private key.
/// Does not grant access to any desktop or configure unattended access.
pub(crate) fn protect_key(key: &[u8]) -> io::Result<Zeroizing<Vec<u8>>> {
    protect_with_entropy(key, ENTROPY)
}

fn protect_with_entropy(key: &[u8], context: &[u8]) -> io::Result<Zeroizing<Vec<u8>>> {
    if key.is_empty() || key.len() > MAX_SECRET {
        return Err(invalid("invalid key length"));
    }
    let mut secret = Zeroizing::new(key.to_vec());
    let mut entropy = context.to_vec();
    let mut input = blob(&mut secret);
    let mut purpose = blob(&mut entropy);
    let mut out = Output::new();
    let ok = unsafe {
        CryptProtectData(&mut input, ptr::null(), &mut purpose, ptr::null_mut(),
                         ptr::null_mut(), CRYPTPROTECT_UI_FORBIDDEN, &mut out.0)
    };
    if ok == 0 { return Err(io::Error::last_os_error()); }
    out.copy(MAX_PROTECTED)
}

pub(crate) fn unprotect_key(protected: &[u8]) -> io::Result<Zeroizing<Vec<u8>>> {
    unprotect_with_entropy(protected, ENTROPY)
}

fn unprotect_with_entropy(protected: &[u8], context: &[u8]) -> io::Result<Zeroizing<Vec<u8>>> {
    if protected.is_empty() || protected.len() > MAX_PROTECTED {
        return Err(invalid("invalid protected key length"));
    }
    let mut input_data = Zeroizing::new(protected.to_vec());
    let mut entropy = context.to_vec();
    let mut input = blob(&mut input_data);
    let mut purpose = blob(&mut entropy);
    let mut out = Output::new();
    let ok = unsafe {
        CryptUnprotectData(&mut input, ptr::null_mut(), &mut purpose, ptr::null_mut(),
                           ptr::null_mut(), CRYPTPROTECT_UI_FORBIDDEN, &mut out.0)
    };
    if ok == 0 { return Err(io::Error::last_os_error()); }
    out.copy(MAX_SECRET)
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn bundle_entropy_separates_contexts() {
        let protected = protect_with_entropy(b"test bundle", USER_STORE_ENTROPY).unwrap();
        assert_eq!(unprotect_with_entropy(&protected, USER_STORE_ENTROPY).unwrap().as_slice(), b"test bundle");
        assert!(unprotect_with_entropy(&protected, SERVICE_STORE_ENTROPY).is_err());
    }

    #[test]
    fn process_scope_cannot_be_substituted() {
        let system = crate::platform::is_process_running_as_system(std::process::id()).unwrap();
        assert_eq!(IdentityScope::Service.check_process().is_ok(), system);
        assert_eq!(IdentityScope::User.check_process().is_ok(), !system);
    }

    #[test]
    fn impersonated_thread_is_refused() {
        use winapi::um::securitybaseapi::{ImpersonateSelf, RevertToSelf};
        use winapi::um::winnt::SecurityImpersonation;
        assert_ne!(unsafe { ImpersonateSelf(SecurityImpersonation) }, 0);
        let refused = reject_thread_impersonation().is_err();
        let reverted = unsafe { RevertToSelf() };
        assert_ne!(reverted, 0);
        assert!(refused);
        assert!(reject_thread_impersonation().is_ok());
    }

    #[test]
    fn current_user_roundtrip() {
        let key = b"synthetic DPAPI test; not a private key";
        let protected = protect_key(key).unwrap();
        assert_ne!(protected.as_slice(), key);
        assert_eq!(unprotect_key(&protected).unwrap().as_slice(), key);
    }

    #[test]
    fn invalid_lengths_rejected() {
        assert!(protect_key(&[]).is_err());
        assert!(unprotect_key(&[]).is_err());
        assert!(protect_key(&vec![0; MAX_SECRET + 1]).is_err());
        assert!(unprotect_key(&vec![0; MAX_PROTECTED + 1]).is_err());
    }

    #[test]
    fn truncated_or_corrupted_blob_rejected() {
        let protected = protect_key(b"synthetic secret").unwrap();
        assert!(unprotect_key(&protected[..protected.len() / 2]).is_err());
        let mut corrupt = protected.to_vec();
        let mid = corrupt.len() / 2;
        corrupt[mid] ^= 0x80;
        // A mutated payload must never yield a different usable private key.
        if let Ok(value) = unprotect_key(&corrupt) {
            assert_eq!(value.as_slice(), b"synthetic secret");
        }
    }
}
