//! Provisioning-independent policy for the future public OCI server.
//!
//! No production address or trust root is defined here. The current runtime
//! retains its private-only networking policy until all OCI paths are wired
//! to a single pinned profile and the end-to-end security tests pass.

use std::net::{Ipv4Addr, SocketAddrV4};

pub(crate) const ID_PORT: u16 = 21116;
pub(crate) const RELAY_PORT: u16 = 21117;
pub(crate) const NAT_PORT: u16 = 21115;

#[derive(Clone, Copy, PartialEq, Eq)]
pub(crate) enum ServerRole {
    Id,
    Relay,
    Nat,
}

impl ServerRole {
    fn port(self) -> u16 {
        match self {
            Self::Id => ID_PORT,
            Self::Relay => RELAY_PORT,
            Self::Nat => NAT_PORT,
        }
    }
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub(crate) enum ProfileError {
    MissingAddress,
    InvalidAddress,
    NonPublicAddress,
    InvalidTrustRoot,
    UpstreamTrustRoot,
}

/// An immutable, exact address and a *public* Ed25519 verification key.
/// The caller must obtain and verify that key out of band from the owner.
pub(crate) struct PinnedServer {
    ip: Ipv4Addr,
    key: [u8; 32],
}

// A deliberately conservative IPv4-only policy. This is not a reachability
// check; DNS, redirects, or automatic fallback are never authorized by it.
fn allowed_public_ip(ip: Ipv4Addr) -> bool {
    let [a, b, c, _] = ip.octets();
    !(a == 0
        || a == 127
        || a >= 224
        || ip.is_private()
        || ip.is_link_local()
        || (a == 100 && (64..=127).contains(&b))
        || (a == 192 && b == 0 && (c == 0 || c == 2))
        || (a == 192 && b == 88 && c == 99)
        || (a == 198 && (b == 18 || b == 19 || (b == 51 && c == 100)))
        || (a == 203 && b == 0 && c == 113))
}

impl PinnedServer {
    pub(crate) fn new(
        address: &str,
        key: [u8; 32],
        upstream_key: [u8; 32],
    ) -> Result<Self, ProfileError> {
        if address.is_empty() {
            return Err(ProfileError::MissingAddress);
        }
        let ip: Ipv4Addr = address.parse().map_err(|_| ProfileError::InvalidAddress)?;
        if ip.to_string() != address {
            return Err(ProfileError::InvalidAddress);
        }
        if !allowed_public_ip(ip) {
            return Err(ProfileError::NonPublicAddress);
        }
        if key == [0; 32] {
            return Err(ProfileError::InvalidTrustRoot);
        }
        if key == upstream_key {
            return Err(ProfileError::UpstreamTrustRoot);
        }
        Ok(Self { ip, key })
    }

    pub(crate) fn key(&self) -> &[u8; 32] { &self.key }

    pub(crate) fn endpoint(&self, role: ServerRole) -> SocketAddrV4 {
        SocketAddrV4::new(self.ip, role.port())
    }

    /// The explicit host and port must match. A bare address is interpreted
    /// only with the role's fixed default port. No alternative host allowed.
    pub(crate) fn allows_endpoint(&self, endpoint: &str, role: ServerRole) -> bool {
        endpoint == self.ip.to_string() || endpoint == self.endpoint(role).to_string()
    }

    pub(crate) fn allows_key(&self, key: &[u8; 32]) -> bool {
        key == &self.key
    }

    pub(crate) fn allows(&self, endpoint: &str, role: ServerRole, key: &[u8; 32]) -> bool {
        self.allows_endpoint(endpoint, role) && self.allows_key(key)
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    // These are synthetic inputs to pure functions: no network requests.
    const IP: &str = "93.184.216.34";
    const KEY: [u8; 32] = [7; 32];
    const UPSTREAM: [u8; 32] = [8; 32];

    fn profile() -> PinnedServer {
        PinnedServer::new(IP, KEY, UPSTREAM).unwrap()
    }

    #[test]
    fn exact_roles_and_ports() {
        let p = profile();
        for (role, port) in [(ServerRole::Id, ID_PORT), (ServerRole::Relay, RELAY_PORT), (ServerRole::Nat, NAT_PORT)] {
            assert_eq!(p.endpoint(role).port(), port);
            assert!(p.allows(IP, role, &KEY));
            assert!(p.allows(&format!("{IP}:{port}"), role, &KEY));
        }
        assert!(!p.allows("93.184.216.34:21117", ServerRole::Id, &KEY));
        assert!(!p.allows("93.184.216.34:21116", ServerRole::Relay, &KEY));
    }

    #[test]
    fn no_alternate_destination() {
        let p = profile();
        for endpoint in ["", "93.184.216.35", "93.184.216.34:0", "93.184.216.34:443",
            "93.184.216.34:021116", "rs-ny.rustdesk.com", "https://93.184.216.34",
            "93.184.216.34:21116/path", "93.184.216.34@other", "127.0.0.1",
            "[::ffff:93.184.216.34]:21116", "93.184.216.34 "] {
            assert!(!p.allows(endpoint, ServerRole::Id, &KEY), "{endpoint}");
        }
    }

    #[test]
    fn correct_endpoint_does_not_replace_key_check() {
        let p = profile();
        for key in [[0; 32], UPSTREAM, [9; 32]] {
            assert!(!p.allows(IP, ServerRole::Id, &key));
        }
        assert!(!p.allows("93.184.216.35", ServerRole::Id, &KEY));
        assert!(p.allows(IP, ServerRole::Id, &KEY));
    }

    #[test]
    fn reject_empty_or_upstream_root() {
        assert!(matches!(PinnedServer::new(IP, [0;32], UPSTREAM), Err(ProfileError::InvalidTrustRoot)));
        assert!(matches!(PinnedServer::new(IP, UPSTREAM, UPSTREAM), Err(ProfileError::UpstreamTrustRoot)));
    }

    #[test]
    fn reject_non_public_and_special_ranges() {
        for ip in ["0.0.0.0", "10.0.0.1", "100.64.1.1", "127.0.0.1", "169.254.1.1",
            "172.16.0.1", "192.168.0.1", "192.0.0.9", "192.0.2.1", "192.88.99.1",
            "198.18.0.1", "198.51.100.1", "203.0.113.1", "224.1.1.1", "240.1.1.1", "255.255.255.255"] {
            assert!(matches!(PinnedServer::new(ip, KEY, UPSTREAM), Err(ProfileError::NonPublicAddress)), "{ip}");
        }
    }

    #[test]
    fn no_implicit_profile_or_hostname() {
        assert!(matches!(PinnedServer::new("", KEY, UPSTREAM), Err(ProfileError::MissingAddress)));
        for ip in ["example.org", "93.184.216.34:21116", "93.184.216.034", "93.184.216.34 ", "::1"] {
            assert!(matches!(PinnedServer::new(ip, KEY, UPSTREAM), Err(ProfileError::InvalidAddress)), "{ip}");
        }
    }
}
