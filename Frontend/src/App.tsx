import { Toaster } from 'sonner';
import { ErrorBoundary } from '@/components/ErrorBoundary';
import { VillageView } from '@/components/VillageView';

const App = () => (
  <ErrorBoundary
    fallback={
      <main className="village">
        <div className="world-notice">
          <p>Something went wrong while showing the village. Reload the page to try again.</p>
        </div>
      </main>
    }
  >
    <VillageView />
    <Toaster toastOptions={{ className: 'message' }} />
  </ErrorBoundary>
);

export default App;
