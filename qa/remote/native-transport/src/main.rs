// Standalone executable for the synthetic lab only. Uses the identical
// transport module included in the Windows build.
extern crate self as hbb_common;
pub use tokio;
#[path = "../../../../src/remote_tls.rs"]
mod remote_tls;
use remote_tls::{connect_lab, tls_config, send_datagram, receive_datagram, Role};
use std::{io, net::SocketAddr, path::PathBuf};
use tokio::io::{AsyncReadExt, AsyncWriteExt};

#[tokio::main(flavor = "current_thread")]
async fn main() -> Result<(), Box<dyn std::error::Error>> {
    let args: Vec<_> = std::env::args_os().skip(1).collect();
    if args.len() != 4 { return Err("expected lab endpoint and three DER files".into()); }
    let addr: SocketAddr = args[0].to_str().ok_or("invalid endpoint")?.parse()?;
    let config = tls_config(
        std::fs::read(PathBuf::from(&args[1]))?,
        std::fs::read(PathBuf::from(&args[2]))?,
        std::fs::read(PathBuf::from(&args[3]))?,
    )?;
    assert!(connect_lab(addr, "wrong.test", config.clone(), Role::Id).await.is_err());
    let mut tcp = connect_lab(addr, "remote.test", config.clone(), Role::Id).await?;
    // Pinned server's ordinary ID listener: framed empty TestNatRequest.
    tcp.write_all(&[0x0c, 0xa2, 0x01, 0x00]).await?;
    tcp.flush().await?;
    let mut first = [0; 1];
    tokio::time::timeout(std::time::Duration::from_secs(4), tcp.read_exact(&mut first)).await??;
    let nhead = ((first[0] & 3) + 1) as usize;
    let mut head = [0; 4];
    head[0] = first[0];
    tokio::time::timeout(std::time::Duration::from_secs(4), tcp.read_exact(&mut head[1..nhead])).await??;
    let n = (u32::from_le_bytes(head) >> 2) as usize;
    if n > 4096 { return Err(io::Error::new(io::ErrorKind::InvalidData, "oversize response").into()); }
    let mut response = vec![0; n];
    tokio::time::timeout(std::time::Duration::from_secs(4), tcp.read_exact(&mut response)).await??;
    assert!(response.starts_with(&[0xaa, 0x01]), "expected TestNatResponse");
    let mut udp = connect_lab(addr, "remote.test", config, Role::Registration).await?;
    // Synthetic unregistered peer; expected RegisterPeerResponse.
    send_datagram(&mut udp, &[0x32, 0x0b, 0x0a, 0x09, b'l', b'a', b'b', b'n', b'a', b't', b'i', b'v', b'e']).await?;
    let reply = receive_datagram(&mut udp).await?;
    assert_eq!(reply, [0x3a, 0x02, 0x10, 0x01]);
    println!("PASS: native Rust TLS rejects wrong server name and exchanges real TCP/UDP protocol messages");
    Ok(())
}
