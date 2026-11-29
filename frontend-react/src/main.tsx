import React from 'react';
import ReactDOM from 'react-dom/client';
import App from './App';
import { ChartFilterProvider } from './components/shared/ChartFilterContext';
import './index.css';

ReactDOM.createRoot(document.getElementById('root') as HTMLElement).render(
  <React.StrictMode>
    <ChartFilterProvider><App /></ChartFilterProvider>
  </React.StrictMode>
);
