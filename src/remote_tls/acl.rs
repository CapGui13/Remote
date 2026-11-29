//! Read-only ACL gate for the unactivated service credential candidate.
//! No production registry path, no permission changes, no elevation.
use std::{io, mem, ptr};
use winapi::um::{
    accctrl::SE_REGISTRY_KEY,
    aclapi::GetSecurityInfo,
    securitybaseapi::{GetAce, GetSecurityDescriptorControl, GetSecurityDescriptorDacl,
        GetSecurityDescriptorOwner, IsValidAcl, IsValidSecurityDescriptor, IsValidSid,
        IsWellKnownSid},
    winbase::LocalFree,
    winnt::{ACCESS_ALLOWED_ACE, ACCESS_ALLOWED_ACE_TYPE, ACE_HEADER,
        DACL_SECURITY_INFORMATION, OWNER_SECURITY_INFORMATION, KEY_ALL_ACCESS, PACL,
        PSECURITY_DESCRIPTOR, PSID, SE_DACL_PROTECTED, WinBuiltinAdministratorsSid,
        WinLocalSystemSid},
};
use winreg::RegKey;

fn denied() -> io::Error {
    io::Error::new(io::ErrorKind::PermissionDenied, "service credential storage ACL not approved")
}

struct Descriptor(PSECURITY_DESCRIPTOR);
impl Drop for Descriptor {
    fn drop(&mut self) {
        if !self.0.is_null() {
            unsafe { LocalFree(self.0.cast()); }
        }
    }
}

// Standard ACCESS_ALLOWED_ACE: 4-byte header, 4-byte mask, then SID.
fn valid_sid_extent(ace_size: usize, sub_authorities: u8) -> bool {
    sub_authorities <= 15 && ace_size == 16 + 4 * usize::from(sub_authorities)
}

/// Strict candidate policy: protected DACL, trusted owner, explicit allow
/// entries only for SYSTEM and local Administrators, full SYSTEM access.
/// Reject more complex ACLs rather than guessing effective permissions.
/// This does not attest the parent path or establish an enrollment grant.
unsafe fn validate_descriptor(sd: PSECURITY_DESCRIPTOR) -> io::Result<()> {
    if sd.is_null() || IsValidSecurityDescriptor(sd) == 0 { return Err(denied()); }
    let mut control = 0;
    let mut revision = 0;
    if GetSecurityDescriptorControl(sd, &mut control, &mut revision) == 0
        || control & SE_DACL_PROTECTED == 0 { return Err(denied()); }
    let mut owner: PSID = ptr::null_mut();
    let mut defaulted = 0;
    if GetSecurityDescriptorOwner(sd, &mut owner, &mut defaulted) == 0
        || owner.is_null() || IsValidSid(owner) == 0
        || (IsWellKnownSid(owner, WinLocalSystemSid) == 0
            && IsWellKnownSid(owner, WinBuiltinAdministratorsSid) == 0) {
        return Err(denied());
    }
    let mut dacl: PACL = ptr::null_mut();
    let mut present = 0;
    if GetSecurityDescriptorDacl(sd, &mut present, &mut dacl, &mut defaulted) == 0
        || present == 0 || dacl.is_null() || IsValidAcl(dacl) == 0 {
        return Err(denied());
    }
    let count = (*dacl).AceCount;
    if count == 0 || count > 32 { return Err(denied()); }
    let mut system_mask = 0;
    for index in 0..count {
        let mut raw = ptr::null_mut();
        if GetAce(dacl, index as u32, &mut raw) == 0 || raw.is_null() {
            return Err(denied());
        }
        let header = &*raw.cast::<ACE_HEADER>();
        // An ordinary SID has at least 8 bytes, starting at offset 8.
        if header.AceType != ACCESS_ALLOWED_ACE_TYPE || header.AceFlags != 0
            || (header.AceSize as usize) < mem::size_of::<ACCESS_ALLOWED_ACE>() + 4 {
            return Err(denied());
        }
        let ace = &*raw.cast::<ACCESS_ALLOWED_ACE>();
        let sid = ptr::addr_of!(ace.SidStart) as PSID;
        // The size check above guarantees the fixed eight-byte SID header.
        // Validate the declared extent before calling helpers that inspect
        // variable-length subauthorities. Reject malformed or padded ACEs.
        let sub_authorities = *sid.cast::<u8>().add(1);
        if !valid_sid_extent(header.AceSize as usize, sub_authorities)
            || IsValidSid(sid) == 0 { return Err(denied()); }
        if IsWellKnownSid(sid, WinLocalSystemSid) != 0 {
            system_mask |= ace.Mask;
        } else if IsWellKnownSid(sid, WinBuiltinAdministratorsSid) == 0 {
            return Err(denied());
        }
    }
    if system_mask & KEY_ALL_ACCESS != KEY_ALL_ACCESS { return Err(denied()); }
    Ok(())
}

pub(crate) fn check_service_storage(key: &RegKey) -> io::Result<()> {
    let mut sd = Descriptor(ptr::null_mut());
    let result = unsafe {
        GetSecurityInfo(key.raw_handle().cast(), SE_REGISTRY_KEY,
            OWNER_SECURITY_INFORMATION | DACL_SECURITY_INFORMATION,
            ptr::null_mut(), ptr::null_mut(), ptr::null_mut(), ptr::null_mut(), &mut sd.0)
    };
    if result != 0 { return Err(io::Error::from_raw_os_error(result as i32)); }
    unsafe { validate_descriptor(sd.0) }
}

#[cfg(test)]
mod tests {
    use super::*;
    use winapi::shared::sddl::ConvertStringSecurityDescriptorToSecurityDescriptorW;

    fn check(sddl: &str) -> bool {
        let wide: Vec<u16> = sddl.encode_utf16().chain(Some(0)).collect();
        let mut sd = Descriptor(ptr::null_mut());
        let ok = unsafe {
            ConvertStringSecurityDescriptorToSecurityDescriptorW(wide.as_ptr(), 1,
                &mut sd.0, ptr::null_mut())
        };
        assert_ne!(ok, 0, "test descriptor failed to parse");
        unsafe { validate_descriptor(sd.0).is_ok() }
    }

    #[test]
    fn declared_sid_extent_is_bounded_by_ace() {
        for count in 0..=15u8 {
            let extent = 16 + 4 * usize::from(count);
            assert!(valid_sid_extent(extent, count));
            assert!(!valid_sid_extent(extent - 1, count));
            assert!(!valid_sid_extent(extent + 4, count));
        }
        assert!(!valid_sid_extent(80, 16));
        assert!(!valid_sid_extent(1036, 255));
    }

    #[test]
    fn protected_service_acl_accepts_only_trusted_principals() {
        assert!(check("O:SYD:P(A;;KA;;;SY)(A;;KA;;;BA)"));
        assert!(check("O:BAD:P(A;;KA;;;SY)"));
        for rejected in [
            "O:SYD:P(A;;KA;;;SY)(A;;KR;;;BU)",
            "O:SYD:P(A;;KA;;;SY)(A;;KR;;;WD)",
            "O:SYD:(A;;KA;;;SY)",
            "O:BUD:P(A;;KA;;;SY)",
            "O:SYD:P(A;;KR;;;SY)",
            "O:SYD:P(A;CI;KA;;;SY)",
            "O:SYD:P(D;;KR;;;BU)(A;;KA;;;SY)",
            "O:SYD:P",
        ] {
            assert!(!check(rejected), "unexpectedly accepted descriptor: {}", rejected);
        }
    }
}
