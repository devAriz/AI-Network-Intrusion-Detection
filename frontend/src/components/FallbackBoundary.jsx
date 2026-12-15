import { Component } from "react";

/**
 * If a part of the page fails while drawing (for example the 3-D view on an unusual
 * browser), show `fallback` instead of an empty page, and report the problem once.
 * `resetKey` lets the parent try the original again, e.g. when the dataset changes.
 */
export default class FallbackBoundary extends Component {
  constructor(props) {
    super(props);
    this.state = { failed: false, key: props.resetKey };
  }

  static getDerivedStateFromError() {
    return { failed: true };
  }

  static getDerivedStateFromProps(props, state) {
    return props.resetKey !== state.key ? { failed: false, key: props.resetKey } : null;
  }

  componentDidCatch(error) {
    this.props.onFail?.(error);
  }

  render() {
    return this.state.failed ? this.props.fallback : this.props.children;
  }
}
