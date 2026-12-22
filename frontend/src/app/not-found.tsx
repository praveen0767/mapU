import Link from 'next/link';

export default function NotFound() {
  return (
    <div className="min-h-screen bg-mapu-canvas flex items-center justify-center p-6">
      <div className="max-w-md w-full bg-white rounded-lg border border-mapu-border p-8 text-center space-y-4 shadow-sm">
        <div className="text-xs font-mono font-bold uppercase text-mapu-gold-text">HTTP 404</div>
        <h1 className="text-xl font-bold text-mapu-navy">Page Not Found</h1>
        <p className="text-xs text-mapu-muted leading-relaxed">
          The requested mapU route does not exist. Return to portal selection to access your
          authorised workspace.
        </p>
        <div className="pt-2">
          <Link
            href="/portal"
            className="inline-flex items-center justify-center px-4 py-2 rounded-md bg-mapu-navy text-white text-xs font-semibold hover:bg-mapu-secondary"
          >
            Return to Portal Selection
          </Link>
        </div>
      </div>
    </div>
  );
}
