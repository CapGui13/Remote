//! Native TLS adapter candidate. Only loopback laboratory endpoints are
//! accepted. No runtime configuration, no credential storage, no fallback.
use std::{io, net::SocketAddr, sync::Arc, time::Duration};
use hbb_common::tokio::{io::{AsyncReadExt, AsyncWriteExt}, net::TcpStream, time::timeout};
use tokio_rustls::{client::TlsStream, rustls::{self, pki_types::{CertificateDer, PrivateKeyDer, ServerName, UnixTime}}, TlsConnector};

const DEADLINE: Duration = Duration::from_secs(5);
const MAX_DATAGRAM: usize = 65507;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub(crate) enum Role { Id = 2, Relay = 3, Registration = 4 }

impl TryFrom<u8> for Role {
    type Error = io::Error;
    fn try_from(role: u8) -> io::Result<Self> {
        match role {
            2 => Ok(Self::Id),
            3 => Ok(Self::Relay),
            4 => Ok(Self::Registration),
            _ => Err(io::Error::new(io::ErrorKind::InvalidInput, "unsupported transport role")),
        }
    }
}

fn invalid(error: impl std::fmt::Display) -> io::Error {
    io::Error::new(io::ErrorKind::InvalidInput, error.to_string())
}

async fn bounded<T>(f: impl std::future::Future<Output = io::Result<T>>) -> io::Result<T> {
    timeout(DEADLINE, f).await.map_err(|_| io::Error::new(io::ErrorKind::TimedOut, "laboratory transport timeout"))?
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

pub(crate) async fn connect_lab(
    addr: SocketAddr, expected_name: &str, config: Arc<rustls::ClientConfig>, role: Role,
) -> io::Result<TlsStream<TcpStream>> {
    if !addr.ip().is_loopback() || addr.port() == 0 || !addr.is_ipv4() {
        return Err(invalid("only IPv4 loopback laboratory endpoints are permitted"));
    }
    let name = ServerName::try_from(expected_name.to_owned()).map_err(invalid)?;
    let socket = bounded(TcpStream::connect(addr)).await?;
    socket.set_nodelay(true)?;
    let mut tls = bounded(TlsConnector::from(config).connect(name, socket)).await?;
    bounded(tls.write_all(&[role as u8])).await?;
    bounded(tls.flush()).await?;
    Ok(tls)
}

pub(crate) async fn send_datagram(stream: &mut TlsStream<TcpStream>, data: &[u8]) -> io::Result<()> {
    if data.is_empty() || data.len() > MAX_DATAGRAM {
        return Err(invalid("invalid datagram length"));
    }
    bounded(stream.write_all(&(data.len() as u16).to_be_bytes())).await?;
    bounded(stream.write_all(data)).await?;
    bounded(stream.flush()).await
}

pub(crate) async fn receive_datagram(stream: &mut TlsStream<TcpStream>) -> io::Result<Vec<u8>> {
    let mut len = [0; 2];
    bounded(stream.read_exact(&mut len)).await?;
    let len = u16::from_be_bytes(len) as usize;
    if len == 0 || len > MAX_DATAGRAM {
        return Err(invalid("invalid datagram length"));
    }
    let mut data = vec![0; len];
    bounded(stream.read_exact(&mut data)).await?;
    Ok(data)
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn only_fixed_roles_are_allowed() {
        for role in [0, 1, 5, 255] { assert!(Role::try_from(role).is_err()); }
        for role in [2, 3, 4] { assert!(Role::try_from(role).is_ok()); }
    }
}

#[cfg(windows)]
mod adapter;

#[cfg(windows)]
mod identity;

#[cfg(windows)]
mod store;

#[cfg(windows)]
mod acl;
