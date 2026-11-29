//! Compiles against the engine's existing framed stream constructor.
//! Deliberately not connected to the active client/server code.
use hbb_common::{tcp::FramedStream, ResultType};
use std::{net::SocketAddr, sync::Arc};
use tokio_rustls::rustls;
use super::{connect_lab, Role};

pub(crate) async fn framed_lab(
    addr: SocketAddr, name: &str, config: Arc<rustls::ClientConfig>, role: Role,
) -> ResultType<FramedStream> {
    if role == Role::Registration {
        return Err(hbb_common::anyhow::anyhow!("registration uses datagram framing"));
    }
    let stream = connect_lab(addr, name, config, role).await?;
    let local = stream.get_ref().0.local_addr()?;
    Ok(FramedStream::from(stream, local))
}


#[cfg(test)]
mod tests {
    use super::*;
    use hbb_common::tokio::{self, io::AsyncReadExt, net::TcpListener};
    use tokio_rustls::{TlsAcceptor, rustls::pki_types::{CertificateDer, PrivateKeyDer}};

    // Explicit CI-only invocation with ephemeral OpenSSL fixtures. Both
    // endpoints are loopback and exchange only inert synthetic messages.
    #[test]
    #[ignore = "requires ephemeral test certificate fixtures"]
    fn framed_tls_preserves_engine_security_boundary() {
        let dir = std::path::PathBuf::from(std::env::var_os("REMOTE_TLS_FIXTURES")
            .expect("missing test fixture directory"));
        let read = |name| std::fs::read(dir.join(name)).unwrap();
        let provider = Arc::new(rustls::crypto::ring::default_provider());
        let mut roots = rustls::RootCertStore::empty();
        roots.add(CertificateDer::from(read("ca.der"))).unwrap();
        let verifier = rustls::server::WebPkiClientVerifier::builder_with_provider(
            Arc::new(roots), provider.clone()).build().unwrap();
        let server = rustls::ServerConfig::builder_with_provider(provider)
            .with_protocol_versions(&[&rustls::version::TLS13]).unwrap()
            .with_client_cert_verifier(verifier)
            .with_single_cert(vec![CertificateDer::from(read("server.der"))],
                PrivateKeyDer::try_from(read("server-key.der")).unwrap()).unwrap();
        let client = super::super::tls_config(read("ca.der"), read("client.der"), read("client-key.der")).unwrap();
        tokio::runtime::Builder::new_current_thread().enable_all().build().unwrap().block_on(async {
            let listener = TcpListener::bind("127.0.0.1:0").await.unwrap();
            let addr = listener.local_addr().unwrap();
            assert!(framed_lab(addr, "remote.test", client.clone(), Role::Registration).await.is_err());
            let server_task = async {
                let (socket, peer) = listener.accept().await.unwrap();
                let mut stream = TlsAcceptor::from(Arc::new(server)).accept(socket).await.unwrap();
                let mut role = [0];
                stream.read_exact(&mut role).await.unwrap();
                assert_eq!(role, [Role::Id as u8]);
                let mut framed = FramedStream::from(stream, peer);
                assert!(!framed.is_secured(), "TLS must not stand in for peer authentication");
                let request = framed.next_timeout(3000).await.unwrap().unwrap();
                assert_eq!(&request[..], b"synthetic-engine-request");
                framed.set_send_timeout(3000);
                framed.send_raw(b"synthetic-engine-reply".to_vec()).await.unwrap();
            };
            let client_task = async {
                let mut framed = framed_lab(addr, "remote.test", client, Role::Id).await.unwrap();
                assert!(framed.local_addr().ip().is_loopback());
                assert!(!framed.is_secured(), "outer TLS alone does not authenticate the desktop peer");
                framed.set_send_timeout(3000);
                framed.send_raw(b"synthetic-engine-request".to_vec()).await.unwrap();
                let reply = framed.next_timeout(3000).await.unwrap().unwrap();
                assert_eq!(&reply[..], b"synthetic-engine-reply");
            };
            tokio::time::timeout(std::time::Duration::from_secs(12), async {
                tokio::join!(server_task, client_task);
            }).await.unwrap();
        });
    }
}
