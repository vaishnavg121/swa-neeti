/** Countries offered for phone sign-in. `pattern` checks the national number, without the leading zero. */
export const COUNTRIES = [
  { id: "IN", name: "India", code: "91", pattern: /^[6-9]\d{9}$/ },
  { id: "AE", name: "United Arab Emirates", code: "971", pattern: /^5\d{8}$/ },
  { id: "AU", name: "Australia", code: "61", pattern: /^4\d{8}$/ },
  { id: "CA", name: "Canada", code: "1", pattern: /^[2-9]\d{9}$/ },
  { id: "GB", name: "United Kingdom", code: "44", pattern: /^7\d{9}$/ },
  { id: "SG", name: "Singapore", code: "65", pattern: /^[89]\d{7}$/ },
  { id: "US", name: "United States", code: "1", pattern: /^[2-9]\d{9}$/ },
];

/** The number in international (E.164) form, or null when it is not a mobile number of that country. */
export function toE164(countryId: string, input: string): string | null {
  const country = COUNTRIES.find((item) => item.id === countryId);
  if (!country || /[^\d\s()+.-]/.test(input)) return null;
  let digits = input.replace(/\D/g, "");
  if (input.trim().startsWith("+")) {
    if (!digits.startsWith(country.code)) return null;
    digits = digits.slice(country.code.length);
  }
  digits = digits.replace(/^0/, "");
  return country.pattern.test(digits) ? `+${country.code}${digits}` : null;
}
