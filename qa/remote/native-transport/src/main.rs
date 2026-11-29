// Standalone executable for the synthetic lab only. Uses the identical
// transport module included in the Windows build.
extern crate self as hbb_common;
pub use tokio;
#[path = "../../../../src/remote_tls.rs"]
mod remote_tls;
use remote_tls::{connect_lab, tls_config, tls_config_at, send_datagram, receive_datagram, Role};
use tokio_rustls::rustls::pki_types::UnixTime;
use std::{io, net::SocketAddr, path::PathBuf};
use tokio::io::{AsyncReadExt, AsyncWriteExt};

#[tokio::main(flavor = "current_thread")]
async fn main() -> Result<(), Box<dyn std::error::Error>> {
    let args: Vec<_> = std::env::args_os().skip(1).collect();
    if args.len() != 11 { return Err("expected isolated lab credentials and pairing metadata".into()); }
    let addr: SocketAddr = args[0].to_str().ok_or("invalid endpoint")?.parse()?;
    let read = |i: usize| std::fs::read(PathBuf::from(&args[i]));
    let config = tls_config(read(1)?, read(2)?, read(3)?)?;
    assert!(tls_config(read(1)?, read(2)?, read(5)?).is_err(), "mismatched private key");
    assert!(tls_config(read(8)?, read(2)?, read(3)?).is_err(), "untrusted client issuer");
    assert!(tls_config(read(1)?, read(9)?, read(10)?).is_err(), "server-only certificate");
    let later = UnixTime::since_unix_epoch(std::time::Duration::from_secs(
        UnixTime::now().as_secs() + 3 * 86400));
    assert!(tls_config_at(read(1)?, read(2)?, read(3)?, later).is_err(), "expired certificate");
    assert!(tls_config(read(1)?, vec![0; 16 * 1024 + 1], read(3)?).is_err(), "oversized certificate");
    println!("PASS: native credential validation rejects key mismatch, wrong issuer, wrong usage, expired and oversized certificate");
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
    let mut udp = connect_lab(addr, "remote.test", config.clone(), Role::Registration).await?;
    // Synthetic unregistered peer; expected RegisterPeerResponse.
    send_datagram(&mut udp, &[0x32, 0x0b, 0x0a, 0x09, b'l', b'a', b'b', b'n', b'a', b't', b'i', b'v', b'e']).await?;
    let reply = receive_datagram(&mut udp).await?;
    assert_eq!(reply, [0x3a, 0x02, 0x10, 0x01]);
    println!("PASS: native Rust TLS rejects wrong server name and exchanges real TCP/UDP protocol messages");
    drop(udp);
    drop(tcp);
    let other = tls_config(
        std::fs::read(PathBuf::from(&args[1]))?,
        std::fs::read(PathBuf::from(&args[4]))?,
        std::fs::read(PathBuf::from(&args[5]))?,
    )?;
    let pairing = args[6].to_str().ok_or("invalid synthetic pairing")?.as_bytes();
    let relay_key = args[7].to_str().ok_or("invalid public relay key")?.as_bytes();
    if pairing.len() != 36 || relay_key.len() != 44 {
        return Err("invalid laboratory pairing metadata".into());
    }
    // Protobuf RequestRelay: UUID and public server key only; inert lab.
    let mut inner = vec![0x12, 36];
    inner.extend_from_slice(pairing);
    inner.extend_from_slice(&[0x32, 44]);
    inner.extend_from_slice(relay_key);
    let mut payload = vec![0x92, 0x01, inner.len() as u8];
    payload.extend_from_slice(&inner);
    let mut request = (((payload.len() as u16) << 2) | 1).to_le_bytes().to_vec();
    request.extend_from_slice(&payload);
    let mut a = connect_lab(addr, "remote.test", config, Role::Relay).await?;
    let mut b = connect_lab(addr, "remote.test", other, Role::Relay).await?;
    a.write_all(&request).await?;
    a.flush().await?;
    b.write_all(&request).await?;
    b.flush().await?;
    tokio::time::sleep(std::time::Duration::from_millis(500)).await;
    a.write_all(b"native-A").await?;
    a.flush().await?;
    let mut buf = [0; 8];
    tokio::time::timeout(std::time::Duration::from_secs(4), b.read_exact(&mut buf)).await??;
    assert_eq!(&buf, b"native-A");
    b.write_all(b"native-B").await?;
    b.flush().await?;
    tokio::time::timeout(std::time::Duration::from_secs(4), a.read_exact(&mut buf)).await??;
    assert_eq!(&buf, b"native-B");
    println!("PASS: two native TLS streams carry inert bytes via explicitly approved real relay");
    Ok(())
}
