/**
 * Entry point: mounts <App/> into index.html (StrictMode: effects run twice in dev, on purpose).
 */
import React from 'react';
import ReactDOM from 'react-dom/client';
import App from './App';

ReactDOM.createRoot(document.getElementById('root')!).render(
  <React.StrictMode>
    <App />
  </React.StrictMode>,
);
