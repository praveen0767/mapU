export interface CadreWhatsAppContact {
  full_name: string;
  serial_number: number | string;
  village: string;
  phone_number: string;
  booth_code?: string | null;
  booth_name?: string | null;
  booth_short?: string | null;
  booth_number?: number | null;
  constituency_code?: string | null;
}

/**
 * Normalise Indian cadre phone numbers (for example 8408961913) into the
 * international format required by WhatsApp click-to-chat links.
 */
export function normalizeWhatsAppPhoneNumber(phone: string): string | null {
  let digits = phone.replace(/\D/g, '');
  if (!digits) return null;

  if (digits.startsWith('00')) {
    digits = digits.slice(2);
  }

  if (digits.length === 10) {
    digits = `91${digits}`;
  } else if (digits.length === 11 && digits.startsWith('0')) {
    digits = `91${digits.slice(1)}`;
  } else if (digits.length === 13 && digits.startsWith('091')) {
    digits = `91${digits.slice(3)}`;
  }

  return digits.length >= 10 ? digits : null;
}

/**
 * Template pre-filled into the WhatsApp chat when a cadre phone number is
 * clicked. Keep this in one place so the directory and geospatial roster stay
 * consistent.
 */
export function buildCadreWhatsAppMessage(cadre: CadreWhatsAppContact): string {
  const boothLabel =
    cadre.booth_short?.trim() ||
    [cadre.booth_code, cadre.booth_name].filter(Boolean).join(' — ');

  const lines = [
    `Hello ${cadre.full_name},`,
    '',
    'Your party cadre details:',
    `• Name: ${cadre.full_name}`,
    `• Cadre Serial No: ${cadre.serial_number}`,
    `• Village: ${cadre.village}`,
  ];

  if (boothLabel) {
    lines.push(`• Polling Booth: ${boothLabel}`);
  }
  if (cadre.booth_number !== null && cadre.booth_number !== undefined) {
    lines.push(`• Booth No: ${cadre.booth_number}`);
  }
  if (cadre.constituency_code) {
    lines.push(`• Constituency: ${cadre.constituency_code}`);
  }

  lines.push(`• Phone Number: ${cadre.phone_number}`);
  lines.push('', 'Please reply to confirm your details and availability.');

  return lines.join('\n');
}

export function buildCadreWhatsAppUrl(cadre: CadreWhatsAppContact): string | null {
  const phone = normalizeWhatsAppPhoneNumber(cadre.phone_number);
  if (!phone) return null;
  return `https://wa.me/${phone}?text=${encodeURIComponent(buildCadreWhatsAppMessage(cadre))}`;
}
