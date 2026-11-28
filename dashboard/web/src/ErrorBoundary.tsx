import { Component, type ReactNode } from "react";

// Keeps one broken panel from blanking the whole page during a live demo.
export class ErrorBoundary extends Component<{ children: ReactNode; resetKey: string }, { error: Error | null }> {
  state: { error: Error | null } = { error: null };

  static getDerivedStateFromError(error: Error) {
    return { error };
  }

  componentDidUpdate(prev: { resetKey: string }) {
    if (prev.resetKey !== this.props.resetKey && this.state.error) this.setState({ error: null });
  }

  render() {
    if (!this.state.error) return this.props.children;
    return (
      <div className="rounded-md border border-warn/50 px-4 py-3 text-[13px] text-warn">
        This screen could not render the current snapshot ({this.state.error.message}). Other screens still work; it retries on the next poll.
      </div>
    );
  }
}
