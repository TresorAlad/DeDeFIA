import { Component } from "react";

export default class ErrorBoundary extends Component {
  constructor(props) {
    super(props);
    this.state = { error: null };
  }

  static getDerivedStateFromError(error) {
    return { error };
  }

  componentDidCatch(error) {
    console.error("[DeDeFIA]", error);
  }

  render() {
    if (this.state.error) {
      return (
        <div className="flex min-h-screen items-center justify-center bg-background p-md text-on-background">
          <div className="max-w-md rounded border border-critical/30 bg-surface-container-low p-md text-center">
            <h1 className="font-headline-sm text-critical">Erreur d&apos;affichage</h1>
            <p className="mt-sm text-[14px] text-on-surface-variant">
              Une erreur a interrompu le chargement de la page. Rechargez ou reconnectez-vous.
            </p>
            <p className="mt-sm font-data-mono text-[11px] text-on-surface-variant">
              {this.state.error.message}
            </p>
            <div className="mt-md flex flex-wrap justify-center gap-sm">
              <button
                type="button"
                className="btn-primary px-sm py-xs"
                onClick={() => window.location.reload()}
              >
                Recharger
              </button>
              <a href="/login" className="btn-ghost px-sm py-xs">
                Connexion
              </a>
            </div>
          </div>
        </div>
      );
    }
    return this.props.children;
  }
}
