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
