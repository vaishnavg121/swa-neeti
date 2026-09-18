import { createContext, useContext, useState, useEffect } from "react";
import { X, BookOpen, FileText } from "@phosphor-icons/react";

export type SourceType = "legal" | "factual" | "issue" | "fact" | "requirement" | "argument" | "gap";

export interface SourceData {
  type: SourceType;
  id: string;
  title: string;
  citation?: string | null;
  snippet?: string | null;
  url?: string | null;
  metadata?: Record<string, unknown>;
}

interface SourceInspectorContextType {
  selectedSource: SourceData | null;
  inspectSource: (source: SourceData) => void;
  closeInspector: () => void;
}

export const SourceInspectorContext = createContext<SourceInspectorContextType>({
  selectedSource: null,
  inspectSource: () => {},
  closeInspector: () => {},
});

export function SourceInspectorProvider({ children }: { children: React.ReactNode }) {
  const [selectedSource, setSelectedSource] = useState<SourceData | null>(null);

  const inspectSource = (source: SourceData) => setSelectedSource(source);
  const closeInspector = () => setSelectedSource(null);

  return (
    <SourceInspectorContext.Provider value={{ selectedSource, inspectSource, closeInspector }}>
      {children}
    </SourceInspectorContext.Provider>
  );
}

export function useSourceInspector() {
  return useContext(SourceInspectorContext);
}

export function SourceInspector() {
  const { selectedSource, closeInspector } = useSourceInspector();
  const [isOpen, setIsOpen] = useState(false);

  useEffect(() => {
    setIsOpen(!!selectedSource);
  }, [selectedSource]);

  const handleClose = () => {
    setIsOpen(false);
    setTimeout(closeInspector, 300); // let animation finish
  };

  return (
    <>
      {/* Mobile/Tablet Backdrop */}
      {isOpen && (
        <div 
          className="fixed inset-0 bg-shell-base/80 backdrop-blur-sm z-40 lg:hidden"
          onClick={handleClose}
        />
      )}

      {/* Inspector Panel */}
      <aside 
        className={`fixed z-50 flex flex-col bg-surface-base border-border-subtle transition-transform duration-300
          bottom-0 left-0 w-full h-[80vh] rounded-t-2xl border-t lg:border-t-0 lg:rounded-none
          lg:relative lg:top-auto lg:right-auto lg:bottom-auto lg:left-auto lg:w-80 lg:h-full lg:border-l
          ${
            isOpen 
              ? "translate-y-0 lg:translate-y-0 lg:translate-x-0" 
              : "translate-y-full lg:translate-y-0 lg:hidden"
          }
        `}
      >
        <div className="p-4 border-b border-border-subtle flex justify-between items-center bg-surface-raised shrink-0 rounded-t-2xl lg:rounded-none">
          <h2 className="font-display text-md font-medium text-text-primary">Source Inspector</h2>
          <button onClick={handleClose} className="text-text-muted hover:text-text-primary p-1 rounded-md hover:bg-shell-secondary-alt transition-colors">
            <X size={16} />
          </button>
        </div>

        <div className="p-4 flex-1 overflow-y-auto">
          {!selectedSource ? (
            <div className="p-6 bg-shell-secondary-alt border border-border-subtle border-dashed rounded-lg text-sm text-text-muted text-center mt-4">
              Select a citation or evidence link to inspect the source material.
            </div>
          ) : (
            <div className="flex flex-col gap-4">
              <div className="flex items-start gap-3">
                <div className="mt-1">
                  {selectedSource.type === "legal" ? (
                    <BookOpen className="text-accent-brass" size={20} />
                  ) : (
                    <FileText className="text-accent-brass" size={20} />
                  )}
                </div>
                <div>
                  <h3 className="text-sm font-medium text-text-primary">{selectedSource.title}</h3>
                  {selectedSource.citation && (
                    <p className="text-xs text-text-muted mt-1 font-mono">{selectedSource.citation}</p>
                  )}
                </div>
              </div>

              {selectedSource.snippet ? (
                <div className="bg-shell-secondary-alt border border-border-subtle rounded-lg p-3 relative mt-2">
                  <div className="absolute top-0 left-0 w-1 h-full bg-accent-brass rounded-l-lg"></div>
                  <p className="text-sm text-text-secondary italic leading-relaxed pl-2">
                    &quot;{selectedSource.snippet}&quot;
                  </p>
                </div>
              ) : (
                <div className="bg-semantic-error/10 border border-semantic-error/20 rounded-lg p-3 mt-2 text-semantic-error text-sm text-center">
                  SOURCE_UNAVAILABLE
                </div>
              )}
            </div>
          )}
        </div>
      </aside>
    </>
  );
}
