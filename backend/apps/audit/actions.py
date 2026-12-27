"""Audit action names (stable strings; the Admin Console shows a label for each)."""

LOGIN_SUCCEEDED = "auth.login_succeeded"
LOGIN_FAILED = "auth.login_failed"
LOGIN_LOCKED = "auth.login_locked"
LOGOUT = "auth.logout"
SESSION_EXPIRED = "auth.session_expired"
MFA_VERIFIED = "auth.mfa_verified"
MFA_FAILED = "auth.mfa_failed"
MFA_ATTEMPTS_EXCEEDED = "auth.mfa_attempts_exceeded"
MFA_ENROLLED = "auth.mfa_enrolled"
MFA_DISABLED = "auth.mfa_disabled"
MFA_RESET = "auth.mfa_reset"
RECOVERY_CODE_USED = "auth.recovery_code_used"
RECOVERY_CODES_REGENERATED = "auth.recovery_codes_regenerated"
PASSWORD_CHANGED = "auth.password_changed"  # noqa: S105 - audit action name
PASSWORD_RESET = "auth.password_reset"  # noqa: S105 - audit action name
ACCESS_DENIED = "auth.access_denied"
PROFILE_UPDATED = "account.profile_updated"
USER_CREATED = "users.created"
USER_UPDATED = "users.updated"
ROLE_CHANGED = "users.role_changed"
USER_DEACTIVATED = "users.deactivated"
USER_REACTIVATED = "users.reactivated"
LOCKOUT_CLEARED = "users.lockout_cleared"
BREAK_GLASS = "recovery.break_glass_reset"
AUDIT_PRUNED = "audit.pruned"
PAGE_CREATED = "cms.page_created"
PAGE_UPDATED = "cms.page_updated"
PAGE_DELETED = "cms.page_deleted"
CONTENT_SAVED = "cms.content_saved"
CONTENT_SUBMITTED = "cms.content_submitted"
CONTENT_REJECTED = "cms.content_rejected"
CONTENT_PUBLISHED = "cms.content_published"
CONTENT_UNPUBLISHED = "cms.content_unpublished"
CONTENT_RESTORED = "cms.content_restored"
CONTENT_PUBLISH_REFUSED = "cms.content_publish_refused"
# Form Field Manager (FM-1): a field-list change by someone who is not a Super Admin.
FORM_FIELDS_REFUSED = "cms.form_fields_refused"
MENU_UPDATED = "cms.menu_updated"
SETTINGS_UPDATED = "cms.settings_updated"
SITE_SAVED = "cms.site_saved"
SITE_SUBMITTED = "cms.site_submitted"
SITE_REJECTED = "cms.site_rejected"
SITE_PUBLISHED = "cms.site_published"
SITE_RESTORED = "cms.site_restored"
SITE_PUBLISH_REFUSED = "cms.site_publish_refused"
ACADEMIC_CREATED = "academics.created"
ACADEMIC_UPDATED = "academics.updated"
ACADEMIC_DELETED = "academics.deleted"
ACADEMIC_RESTORED = "academics.restored"
ACADEMIC_APPROVAL_REFUSED = "academics.approval_refused"
MEDIA_UPLOADED = "media.uploaded"
MEDIA_UPDATED = "media.updated"
MEDIA_REPLACED = "media.replaced"
MEDIA_VERSION_USED = "media.version_used"
MEDIA_BINNED = "media.binned"
MEDIA_RESTORED = "media.restored"
MEDIA_PURGED = "media.purged"
MEDIA_FOLDER_CREATED = "media.folder_created"
MEDIA_FOLDER_RENAMED = "media.folder_renamed"
MEDIA_FOLDER_DELETED = "media.folder_deleted"
REPORT_EXPORTED = "reports.exported_csv"
REPORT_PRINTED = "reports.printed"
# Enquiries (Stage 4B-2). Target = the enquiry reference only, never values.
ENQUIRY_VIEWED = "enquiries.viewed"
ENQUIRY_STATUS_CHANGED = "enquiries.status_changed"
ENQUIRY_ASSIGNED = "enquiries.assignment_changed"
ENQUIRY_NOTE_ADDED = "enquiries.note_added"
ENQUIRY_DUPLICATE_MARKED = "enquiries.duplicate_marked"
ENQUIRY_DUPLICATE_CLEARED = "enquiries.duplicate_cleared"
# Privacy requests (Stage 4B-4). Reason = a code; never values or note text.
PRIVACY_REQUEST_RECORDED = "enquiries.privacy_request_recorded"
PRIVACY_REQUEST_VERIFIED = "enquiries.privacy_request_verified"
PRIVACY_REQUEST_DECLINED = "enquiries.privacy_request_declined"
PRIVACY_CORRECTION_REFUSED = "enquiries.correction_refused"
DETAILS_CORRECTED = "enquiries.details_corrected"
# Testimonials (Stage 5-2). Target = the testimonial reference only; changed
# field names and a reason code, never names, wording or consent details.
TESTIMONIAL_CREATED = "testimonials.created"
TESTIMONIAL_EDITED = "testimonials.edited"
TESTIMONIAL_WORDING_CORRECTED = "testimonials.wording_corrected"
TESTIMONIAL_SUBMITTED = "testimonials.submitted"
TESTIMONIAL_RETURNED = "testimonials.returned"
TESTIMONIAL_PUBLISHED = "testimonials.published"
TESTIMONIAL_UNPUBLISHED = "testimonials.unpublished"
TESTIMONIAL_ARCHIVED = "testimonials.archived"
TESTIMONIAL_RESTORED = "testimonials.restored"
TESTIMONIAL_REVISION_RESTORED = "testimonials.revision_restored"
TESTIMONIAL_CONSENT_WITHDRAWN = "testimonials.consent_withdrawn"

LABELS = {
    LOGIN_SUCCEEDED: "Signed in",
    LOGIN_FAILED: "Sign-in failed",
    LOGIN_LOCKED: "Sign-in blocked (locked)",
    LOGOUT: "Signed out",
    SESSION_EXPIRED: "Session expired",
    MFA_VERIFIED: "MFA verified",
    MFA_FAILED: "MFA code rejected",
    MFA_ATTEMPTS_EXCEEDED: "Too many MFA attempts",
    MFA_ENROLLED: "MFA set up",
    MFA_DISABLED: "MFA turned off",
    MFA_RESET: "MFA reset",
    RECOVERY_CODE_USED: "Recovery code used",
    RECOVERY_CODES_REGENERATED: "Recovery codes regenerated",
    PASSWORD_CHANGED: "Password changed",
    PASSWORD_RESET: "Temporary password set",
    ACCESS_DENIED: "Access denied",
    PROFILE_UPDATED: "Profile updated",
    USER_CREATED: "Admin user created",
    USER_UPDATED: "Admin user updated",
    ROLE_CHANGED: "Role changed",
    USER_DEACTIVATED: "Admin user deactivated",
    USER_REACTIVATED: "Admin user reactivated",
    LOCKOUT_CLEARED: "Sign-in lockout cleared",
    BREAK_GLASS: "Break-glass access reset",
    AUDIT_PRUNED: "Old audit events removed",
    PAGE_CREATED: "Page created",
    PAGE_UPDATED: "Page details changed",
    PAGE_DELETED: "Page deleted",
    CONTENT_SAVED: "Page draft saved",
    CONTENT_SUBMITTED: "Page submitted for review",
    CONTENT_REJECTED: "Changes requested on page",
    CONTENT_PUBLISHED: "Page published",
    CONTENT_UNPUBLISHED: "Page unpublished",
    CONTENT_RESTORED: "Earlier page version restored",
    MENU_UPDATED: "Menu changed",
    SETTINGS_UPDATED: "Site settings changed",
    SITE_SAVED: "Website settings draft saved",
    SITE_SUBMITTED: "Website settings submitted for review",
    SITE_REJECTED: "Changes requested on website settings",
    SITE_PUBLISHED: "Website settings published",
    SITE_RESTORED: "Earlier website settings restored",
    ACADEMIC_CREATED: "Academic record created",
    ACADEMIC_UPDATED: "Academic record changed",
    ACADEMIC_DELETED: "Academic record deleted",
    ACADEMIC_RESTORED: "Earlier academic record restored",
    ACADEMIC_APPROVAL_REFUSED: "Approval refused: needs a second person",
    CONTENT_PUBLISH_REFUSED: "Page publishing refused: needs a second person",
    FORM_FIELDS_REFUSED: "Form field change refused: Super Admin only",
    SITE_PUBLISH_REFUSED: "Website settings publishing refused: needs a second person",
    MEDIA_UPLOADED: "Image uploaded",
    MEDIA_UPDATED: "Image details changed",
    MEDIA_REPLACED: "Image replaced",
    MEDIA_VERSION_USED: "Other image version chosen",
    MEDIA_BINNED: "Image moved to the recycle bin",
    MEDIA_RESTORED: "Image restored from the recycle bin",
    MEDIA_PURGED: "Image deleted permanently",
    MEDIA_FOLDER_CREATED: "Image folder created",
    MEDIA_FOLDER_RENAMED: "Image folder renamed",
    MEDIA_FOLDER_DELETED: "Image folder deleted",
    REPORT_EXPORTED: "Report downloaded as CSV",
    REPORT_PRINTED: "Report opened for print or PDF",
    ENQUIRY_VIEWED: "Enquiry opened",
    ENQUIRY_STATUS_CHANGED: "Enquiry status changed",
    ENQUIRY_ASSIGNED: "Enquiry assigned, reassigned or unassigned",
    ENQUIRY_NOTE_ADDED: "Internal note added to an enquiry",
    ENQUIRY_DUPLICATE_MARKED: "Enquiry marked as a duplicate",
    ENQUIRY_DUPLICATE_CLEARED: "Enquiry duplicate mark removed",
    PRIVACY_REQUEST_RECORDED: "Privacy request recorded",
    PRIVACY_REQUEST_VERIFIED: "Privacy request verified",
    PRIVACY_REQUEST_DECLINED: "Privacy request declined",
    PRIVACY_CORRECTION_REFUSED: "Privacy correction refused: needs a second person",
    DETAILS_CORRECTED: "Enquiry details corrected (privacy request)",
    TESTIMONIAL_CREATED: "Testimonial created",
    TESTIMONIAL_EDITED: "Testimonial changed",
    TESTIMONIAL_WORDING_CORRECTED: "Testimonial wording corrected (person approved)",
    TESTIMONIAL_SUBMITTED: "Testimonial sent for review",
    TESTIMONIAL_RETURNED: "Testimonial returned to draft",
    TESTIMONIAL_PUBLISHED: "Testimonial published",
    TESTIMONIAL_UNPUBLISHED: "Testimonial unpublished",
    TESTIMONIAL_ARCHIVED: "Testimonial archived",
    TESTIMONIAL_RESTORED: "Testimonial restored from the archive",
    TESTIMONIAL_REVISION_RESTORED: "Earlier testimonial version restored",
    TESTIMONIAL_CONSENT_WITHDRAWN: "Testimonial consent withdrawn (unpublished and archived)",
}
