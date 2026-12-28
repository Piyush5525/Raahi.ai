import { Component, type ReactNode } from 'react';

/** A mistake in one page must never leave the whole screen empty. */
export class Broken extends Component<{ children: ReactNode }, { bad: boolean }> {
  state = { bad: false };
  static getDerivedStateFromError() { return { bad: true }; }
  render() { return this.state.bad ? <div className="page card"><div className="inner" role="alert"><h2>This page stopped working</h2><p>Reload and check the latest status before submitting again.</p><button className="main" onClick={() => location.reload()}>Reload page</button></div></div> : this.props.children; }
}
