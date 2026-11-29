//! Credential-record codec and DPAPI-backed registry persistence candidate.
//! Caller supplies an explicitly opened storage key. No default path, no
//! installation or service-side activation. Service candidates require a strict ACL.
use super::identity::{protect_bundle, unprotect_bundle, IdentityScope};
use sha2::{Digest, Sha256};
use std::{io, ptr};
use winapi::um::{winreg::RegQueryValueExW, winnt::REG_BINARY as WIN_REG_BINARY};
use winreg::{enums::REG_BINARY, RegKey, RegValue};
use zeroize::Zeroizing;

const MAGIC: &[u8; 8] = b"RMTLS01\0";
const FIELD_LIMIT: usize = 16 * 1024;
const TOTAL_LIMIT: usize = 64 * 1024;
const PROTECTED_LIMIT: usize = 128 * 1024;
const VALUE: &str = "DeviceBundleV1";

fn invalid(message: &'static str) -> io::Error {
    io::Error::new(io::ErrorKind::InvalidData, message)
}

pub(crate) struct Bundle {
    pub ca: Vec<u8>,
    pub cert: Vec<u8>,
    pub key: Zeroizing<Vec<u8>>,
}

impl Bundle {
    fn encode(&self) -> io::Result<Zeroizing<Vec<u8>>> {
        let mut out = Zeroizing::new(Vec::new());
        out.extend_from_slice(MAGIC);
        for field in [self.ca.as_slice(), self.cert.as_slice(), self.key.as_slice()] {
            if field.is_empty() || field.len() > FIELD_LIMIT { return Err(invalid("invalid bundle field")); }
            out.extend_from_slice(&(field.len() as u32).to_le_bytes());
            out.extend_from_slice(field);
        }
        if out.len() > TOTAL_LIMIT { return Err(invalid("bundle too large")); }
        Ok(out)
    }

    fn decode(data: &[u8]) -> io::Result<Self> {
        if data.len() > TOTAL_LIMIT || !data.starts_with(MAGIC) { return Err(invalid("invalid bundle header")); }
        let mut rest = &data[MAGIC.len()..];
        fn take<'a>(rest: &mut &'a [u8]) -> io::Result<&'a [u8]> {
            if rest.len() < 4 { return Err(invalid("truncated bundle length")); }
            let n = u32::from_le_bytes(rest[..4].try_into().unwrap()) as usize;
            *rest = &rest[4..];
            if n == 0 || n > FIELD_LIMIT || n > rest.len() { return Err(invalid("invalid bundle length")); }
            let (field, tail) = rest.split_at(n);
            *rest = tail;
            Ok(field)
        }
        let ca = take(&mut rest)?.to_vec();
        let cert = take(&mut rest)?.to_vec();
        let key = Zeroizing::new(take(&mut rest)?.to_vec());
        if !rest.is_empty() { return Err(invalid("unexpected trailing data")); }
        Ok(Self { ca, cert, key })
    }

    pub(crate) fn check_root(&self, expected_ca_sha256: &[u8; 32]) -> io::Result<()> {
        let actual: [u8; 32] = Sha256::digest(&self.ca).into();
        if &actual != expected_ca_sha256 { return Err(invalid("CA fingerprint mismatch")); }
        Ok(())
    }

    /// The expected fingerprint must come from an independent, explicitly
    /// approved enrollment record, never from the bundle being checked.
    pub(crate) fn check_device(&self, expected_device_sha256: &[u8; 32]) -> io::Result<()> {
        let actual: [u8; 32] = Sha256::digest(&self.cert).into();
        if &actual != expected_device_sha256 {
            return Err(invalid("device certificate fingerprint mismatch"));
        }
        Ok(())
    }
}

/// A single binary registry value preserves a complete protected bundle.
/// The supplied registry key must be restricted to the intended identity.
/// No automatic creation or service authorization happens here.
pub(crate) fn save_candidate(
    store: &RegKey, scope: IdentityScope, bundle: &Bundle, expected_ca_sha256: &[u8; 32],
    expected_device_sha256: &[u8; 32],
) -> io::Result<()> {
    check_storage(store, scope)?;
    bundle.check_root(expected_ca_sha256)?;
    bundle.check_device(expected_device_sha256)?;
    validate_credentials(bundle)?;
    write_envelope(store, scope, bundle)
}

fn check_storage(store: &RegKey, scope: IdentityScope) -> io::Result<()> {
    scope.check_process()?;
    if scope == IdentityScope::Service {
        super::acl::check_service_storage(store)?;
    }
    Ok(())
}

fn validate_credentials(bundle: &Bundle) -> io::Result<()> {
    super::tls_config(bundle.ca.clone(), bundle.cert.clone(), bundle.key.to_vec())?;
    Ok(())
}

// Internal codec/DPAPI primitive; intentionally not an enrollment API.
fn write_envelope(store: &RegKey, scope: IdentityScope, bundle: &Bundle) -> io::Result<()> {
    let encoded = bundle.encode()?;
    let encrypted = protect_bundle(scope, &encoded)?;
    store.set_raw_value(VALUE, &RegValue { vtype: REG_BINARY, bytes: encrypted.to_vec() })
}

pub(crate) fn load_candidate(
    store: &RegKey, scope: IdentityScope, expected_ca_sha256: &[u8; 32],
    expected_device_sha256: &[u8; 32],
) -> io::Result<Bundle> {
    check_storage(store, scope)?;
    let bundle = read_envelope(store, scope, expected_ca_sha256)?;
    bundle.check_device(expected_device_sha256)?;
    validate_credentials(&bundle)?;
    Ok(bundle)
}

fn read_envelope(
    store: &RegKey, scope: IdentityScope, expected_ca_sha256: &[u8; 32],
) -> io::Result<Bundle> {
    scope.check_process()?;
    let value = read_bounded_value(store)?;
    let plaintext = unprotect_bundle(scope, &value)?;
    let bundle = Bundle::decode(&plaintext)?;
    bundle.check_root(expected_ca_sha256)?;
    Ok(bundle)
}

// Bounded allocation even if a hostile registry value is enormous. A
// concurrently growing value returns ERROR_MORE_DATA instead of reallocating.
fn read_bounded_value(store: &RegKey) -> io::Result<Vec<u8>> {
    let name: Vec<u16> = VALUE.encode_utf16().chain(Some(0)).collect();
    let mut data = vec![0u8; PROTECTED_LIMIT];
    let mut size = data.len() as u32;
    let mut kind = 0;
    let status = unsafe {
        RegQueryValueExW(store.raw_handle(), name.as_ptr(), ptr::null_mut(), &mut kind,
            data.as_mut_ptr(), &mut size)
    };
    if status != 0 { return Err(io::Error::from_raw_os_error(status)); }
    if kind != WIN_REG_BINARY || size == 0 || size as usize > PROTECTED_LIMIT {
        return Err(invalid("invalid protected registry value"));
    }
    data.truncate(size as usize);
    Ok(data)
}

pub(crate) fn remove_candidate(store: &RegKey, scope: IdentityScope) -> io::Result<()> {
    check_storage(store, scope)?;
    store.delete_value(VALUE)
}

#[cfg(test)]
mod tests {
    use super::*;
    use winreg::enums::HKEY_CURRENT_USER;

    fn sample() -> Bundle {
        Bundle { ca: b"synthetic ca".to_vec(), cert: b"synthetic certificate".to_vec(),
                 key: Zeroizing::new(b"synthetic key; not a private key".to_vec()) }
    }
    fn fingerprint(b: &Bundle) -> [u8; 32] { Sha256::digest(&b.ca).into() }
    fn device_fingerprint(b: &Bundle) -> [u8; 32] { Sha256::digest(&b.cert).into() }

    #[test]
    fn format_and_root_binding() {
        let b = sample();
        let encoded = b.encode().unwrap();
        let decoded = Bundle::decode(&encoded).unwrap();
        assert_eq!(decoded.key.as_slice(), b.key.as_slice());
        assert!(decoded.check_root(&fingerprint(&b)).is_ok());
        assert!(decoded.check_root(&[0; 32]).is_err());
        for len in 0..encoded.len() {
            assert!(Bundle::decode(&encoded[..len]).is_err());
        }
        let mut trailing = encoded.to_vec();
        trailing.push(0);
        assert!(Bundle::decode(&trailing).is_err());
    }

    #[test]
    fn oversized_field_rejected() {
        let mut b = sample();
        b.ca = vec![0; FIELD_LIMIT + 1];
        assert!(b.encode().is_err());
    }

    // Run explicitly in CI with freshly generated, disposable certificates.
    // No production path, service activation, or machine-wide DPAPI scope.
    #[test]
    #[ignore = "requires ephemeral test certificate fixtures"]
    fn valid_candidate_registry_lifecycle() {
        let dir = std::path::PathBuf::from(std::env::var_os("REMOTE_TLS_FIXTURES")
            .expect("missing test fixture directory"));
        let read = |name| std::fs::read(dir.join(name)).unwrap();
        let b = Bundle { ca: read("ca.der"), cert: read("client.der"),
            key: Zeroizing::new(read("client-key.der")) };
        let expected = fingerprint(&b);
        let expected_device = device_fingerprint(&b);
        let hkcu = RegKey::predef(HKEY_CURRENT_USER);
        let path = format!("Software\\RemoteTlsTest-{}", uuid::Uuid::new_v4());
        let (key, _) = hkcu.create_subkey(&path).unwrap();
        struct Cleanup<'a>(&'a RegKey, String);
        impl Drop for Cleanup<'_> {
            fn drop(&mut self) { let _ = self.0.delete_subkey_all(&self.1); }
        }
        let cleanup = Cleanup(&hkcu, path);
        let scope = IdentityScope::User;
        assert!(scope.check_process().is_ok(), "test requires ordinary user scope");
        assert!(load_candidate(&key, scope, &expected, &expected_device).is_err());
        save_candidate(&key, scope, &b, &expected, &expected_device).unwrap();
        let original = read_bounded_value(&key).unwrap();
        assert!(!original.windows(b.key.len()).any(|x| x == b.key.as_slice()));
        // Corruption of the protected record must fail before any candidate
        // is returned. Restore only the original synthetic fixture.
        let mut damaged = original.clone();
        let midpoint = damaged.len() / 2;
        damaged[midpoint] ^= 0x80;
        key.set_raw_value(VALUE, &RegValue { vtype: REG_BINARY, bytes: damaged }).unwrap();
        assert!(load_candidate(&key, scope, &expected, &expected_device).is_err());
        key.set_raw_value(VALUE, &RegValue { vtype: REG_BINARY, bytes: original.clone() }).unwrap();
        let reopened = hkcu.open_subkey(&cleanup.1).unwrap();
        let restored = load_candidate(&reopened, scope, &expected, &expected_device).unwrap();
        assert_eq!(restored.cert, b.cert);
        assert_eq!(restored.key.as_slice(), b.key.as_slice());
        assert!(load_candidate(&reopened, scope, &[0;32], &expected_device).is_err());
        assert!(load_candidate(&reopened, scope, &expected, &[0;32]).is_err());
        let other = Bundle { ca: b.ca.clone(), cert: read("other-client.der"),
            key: Zeroizing::new(read("other-client-key.der")) };
        // A second genuine certificate from the same CA is not this device.
        validate_credentials(&other).unwrap();
        assert_ne!(device_fingerprint(&other), expected_device);
        assert!(save_candidate(&key, scope, &other, &expected, &expected_device).is_err());
        assert_eq!(read_bounded_value(&key).unwrap(), original);
        // Even a valid protected envelope with another identity must fail.
        write_envelope(&key, scope, &other).unwrap();
        assert!(load_candidate(&reopened, scope, &expected, &expected_device).is_err());
        save_candidate(&key, scope, &b, &expected, &expected_device).unwrap();
        let original = read_bounded_value(&key).unwrap();
        let mismatched = Bundle { ca: b.ca.clone(), cert: b.cert.clone(),
            key: Zeroizing::new(read("server-key.der")) };
        assert!(save_candidate(&key, scope, &mismatched, &expected, &expected_device).is_err());
        assert_eq!(read_bounded_value(&key).unwrap(), original,
            "invalid replacement must leave the valid credential intact");
        assert!(save_candidate(&key, IdentityScope::Service, &b, &expected, &expected_device).is_err());
        drop(reopened);
        remove_candidate(&key, scope).unwrap();
        assert!(load_candidate(&key, scope, &expected, &expected_device).is_err());
        drop(key);
        drop(cleanup);
    }

    #[test]
    fn registry_roundtrip_and_removal() {
        let hkcu = RegKey::predef(HKEY_CURRENT_USER);
        // Temporary test key only; no real Remote configuration is touched.
        let path = format!("Software\\RemoteTlsTest-{}", uuid::Uuid::new_v4());
        let (key, _) = hkcu.create_subkey(&path).unwrap();
        struct Cleanup<'a>(&'a RegKey, String);
        impl Drop for Cleanup<'_> {
            fn drop(&mut self) { let _ = self.0.delete_subkey_all(&self.1); }
        }
        let cleanup = Cleanup(&hkcu, path);
        let scope = if crate::platform::is_process_running_as_system(std::process::id()).unwrap() {
            IdentityScope::Service
        } else { IdentityScope::User };
        let other = if scope == IdentityScope::User { IdentityScope::Service } else { IdentityScope::User };
        let b = sample();
        let expected = fingerprint(&b);
        let expected_device = device_fingerprint(&b);
        assert!(load_candidate(&key, scope, &expected, &expected_device).is_err());
        assert!(save_candidate(&key, scope, &b, &[0;32], &expected_device).is_err());
        // Synthetic byte strings must never be accepted as credentials.
        assert!(save_candidate(&key, scope, &b, &expected, &expected_device).is_err());
        assert!(key.get_raw_value(VALUE).is_err());
        // Test the underlying envelope independently of certificate parsing.
        write_envelope(&key, scope, &b).unwrap();
        let raw = key.get_raw_value(VALUE).unwrap();
        assert!(!raw.bytes.windows(b.key.len()).any(|x| x == b.key.as_slice()));
        let reopened = hkcu.open_subkey(&cleanup.1).unwrap();
        let restored = read_envelope(&reopened, scope, &expected).unwrap();
        assert!(load_candidate(&reopened, scope, &expected, &expected_device).is_err());
        assert_eq!(restored.key.as_slice(), b.key.as_slice());
        assert!(read_envelope(&reopened, other, &expected).is_err());
        assert!(read_envelope(&reopened, scope, &[0;32]).is_err());
        drop(reopened);
        // The temporary HKCU key is not a service-approved storage location.
        // Test removal of the envelope independently of service ACL policy.
        if scope == IdentityScope::User {
            remove_candidate(&key, scope).unwrap();
        } else {
            key.delete_value(VALUE).unwrap();
        }
        key.set_raw_value(VALUE, &RegValue { vtype: REG_BINARY, bytes: vec![0; PROTECTED_LIMIT + 1] }).unwrap();
        assert!(read_bounded_value(&key).is_err());
        key.delete_value(VALUE).unwrap();
        key.set_value(VALUE, &"not binary").unwrap();
        assert!(read_bounded_value(&key).is_err());
        key.delete_value(VALUE).unwrap();
        assert!(read_envelope(&key, scope, &expected).is_err());
        drop(key);
        drop(cleanup);
    }
}
