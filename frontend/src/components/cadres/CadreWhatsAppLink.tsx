'use client';

import { MessageCircle } from 'lucide-react';
import {
  buildCadreWhatsAppUrl,
  type CadreWhatsAppContact,
} from '../../lib/cadreWhatsApp';

interface CadreWhatsAppLinkProps {
  cadre: CadreWhatsAppContact;
  className?: string;
  iconClassName?: string;
}

export function CadreWhatsAppLink({
  cadre,
  className = '',
  iconClassName = 'w-3 h-3',
}: CadreWhatsAppLinkProps) {
  const href = buildCadreWhatsAppUrl(cadre);

  if (!href) {
    return <span className={className}>{cadre.phone_number}</span>;
  }

  return (
    <a
      href={href}
      target="_blank"
      rel="noopener noreferrer"
      title={`Open WhatsApp chat with ${cadre.full_name} (${cadre.phone_number})`}
      aria-label={`Send WhatsApp message to ${cadre.full_name} at ${cadre.phone_number}`}
      className={className}
      onClick={(event) => event.stopPropagation()}
    >
      <MessageCircle className={iconClassName} aria-hidden="true" />
      <span>{cadre.phone_number}</span>
    </a>
  );
}
