//! Shared offline candidate certificate validation, without network access.
//! Used by both the application and the isolated Windows test harness.
use std::{io, sync::Arc};
use tokio_rustls::rustls::{self, pki_types::{CertificateDer, PrivateKeyDer, UnixTime}};

fn invalid(error: impl std::fmt::Display) -> io::Error {
    io::Error::new(io::ErrorKind::InvalidInput, error.to_string())
}

pub(crate) fn tls_config(
    ca_der: Vec<u8>,
    device_cert_der: Vec<u8>,
    device_key_der: Vec<u8>,
) -> io::Result<Arc<rustls::ClientConfig>> {
    tls_config_at(ca_der, device_cert_der, device_key_der, UnixTime::now())
}

/// Explicit clock for isolated laboratory regression tests. All normal callers
/// use tls_config, which checks the current time. No authorization is granted
/// by local validation; the server must independently authorize the device.
pub(crate) fn tls_config_at(
    ca_der: Vec<u8>,
    device_cert_der: Vec<u8>,
    device_key_der: Vec<u8>,
    now: UnixTime,
) -> io::Result<Arc<rustls::ClientConfig>> {
    if [ca_der.len(), device_cert_der.len(), device_key_der.len()]
        .iter().any(|n| *n == 0 || *n > 16 * 1024) {
        return Err(invalid("invalid credential field length"));
    }
    let provider = Arc::new(rustls::crypto::ring::default_provider());
    let mut roots = rustls::RootCertStore::empty();
    roots.add(CertificateDer::from(ca_der)).map_err(invalid)?;
    let certificate = CertificateDer::from(device_cert_der);
    // Candidate bundle format v1 supports a directly signed client
    // certificate, not an arbitrary intermediate chain.
    let verifier = rustls::server::WebPkiClientVerifier::builder_with_provider(
        Arc::new(roots.clone()), provider.clone()).build().map_err(invalid)?;
    verifier.verify_client_cert(&certificate, &[], now).map_err(invalid)?;
    let key = PrivateKeyDer::try_from(device_key_der).map_err(invalid)?;
    let identity = rustls::sign::CertifiedKey::from_der(vec![certificate], key, &provider)
        .map_err(invalid)?;
    // Reject even an unknown key-consistency result: the bundle must prove
    // that its public and private keys match before storage/use.
    identity.keys_match().map_err(invalid)?;
    let config = rustls::ClientConfig::builder_with_provider(provider)
        .with_protocol_versions(&[&rustls::version::TLS13]).map_err(invalid)?
        .with_root_certificates(roots)
        .with_client_cert_resolver(Arc::new(rustls::sign::SingleCertAndKey::from(identity)));
    Ok(Arc::new(config))
}

