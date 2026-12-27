/**
 * Client-side checks that mirror the Django validation (apps/enquiries/
 * serializers.py). They only give faster feedback: the server validates
 * everything again and is the only authority.
 */
const NAME_PATTERN = /^[\p{L}\p{M} .'-]+$/u;
const HAS_LETTER = /\p{L}/u;
const EMAIL_PATTERN = /^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/;

export function validName(value: string) {
  const name = value.trim().replace(/\s+/g, " ");
  return name.length >= 2 && name.length <= 100 && NAME_PATTERN.test(name) && HAS_LETTER.test(name);
}

/** Indian mobile: 10 digits starting 6–9, with optional +91, 91 or 0 prefix. */
export function validMobile(value: string) {
  let digits = value.replace(/[\s\-()]/g, "");
  if (digits.startsWith("+91")) digits = digits.slice(3);
  else if (digits.startsWith("91") && digits.length === 12) digits = digits.slice(2);
  else if (digits.startsWith("0") && digits.length === 11) digits = digits.slice(1);
  return /^[6-9]\d{9}$/.test(digits);
}

export function validEmail(value: string) {
  const email = value.trim();
  return email.length <= 254 && EMAIL_PATTERN.test(email);
}

export function messageLength(value: string) {
  return value.trim().length;
}
