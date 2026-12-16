import { Search, Sparkles } from "lucide-react";
import { useState } from "react";

import { searchDocuments, semanticSearchDocuments } from "../services/api";
import { getErrorMessage } from "../utils/errors";

function SearchPanel() {
  const [query, setQuery] = useState("");
  const [searchMode, setSearchMode] = useState("keyword");
  const [supplierName, setSupplierName] = useState("");
  const [invoiceNumber, setInvoiceNumber] = useState("");

  const [results, setResults] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [hasSearched, setHasSearched] = useState(false);

  const handleSearch = async (event) => {
    event.preventDefault();

    if (query.trim().length < 2) {
      setError("Please enter at least 2 characters.");
      return;
    }

    try {
      setLoading(true);
      setError("");
      setHasSearched(true);

      let data;

      if (searchMode === "semantic") {
        data = await semanticSearchDocuments(query.trim());
      } else {
        data = await searchDocuments({
          q: query.trim(),
          supplier_name: supplierName.trim() || undefined,
          invoice_number: invoiceNumber.trim() || undefined,
          page: 1,
          page_size: 10,
        });
      }

      setResults(data.results || []);
    } catch (err) {
      setResults([]);
      setError(getErrorMessage(err, "Unable to search documents."));
    } finally {
      setLoading(false);
    }
  };

  return (
    <section className="search-panel activity-card">
      <div className="section-heading">
        <div>
          <h2>Document Search</h2>
          <p>Find documents using keywords or natural language.</p>
        </div>
      </div>

      <div className="search-mode-selector">
        <button
          type="button"
          className={searchMode === "keyword" ? "active" : ""}
          onClick={() => setSearchMode("keyword")}
        >
          <Search size={16} />
          Keyword Search
        </button>

        <button
          type="button"
          className={searchMode === "semantic" ? "active" : ""}
          onClick={() => setSearchMode("semantic")}
        >
          <Sparkles size={16} />
          Semantic Search
        </button>
      </div>

      <form onSubmit={handleSearch}>
        <label htmlFor="document-search-query">Search query</label>

        <div className="search-input-wrapper">
          <Search size={19} />

          <input
            id="document-search-query"
            type="text"
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            placeholder={
              searchMode === "keyword"
                ? "Search filename or extracted text..."
                : "Describe the documents you're looking for..."
            }
            minLength={2}
            maxLength={200}
          />

          <button type="submit" disabled={loading}>
            {loading ? "Searching..." : "Search"}
          </button>
        </div>

        {searchMode === "keyword" && (
          <div className="search-filters">
            <div>
              <label htmlFor="supplier-filter">Supplier name</label>
              <input
                id="supplier-filter"
                value={supplierName}
                onChange={(event) => setSupplierName(event.target.value)}
                placeholder="e.g. ABC Ltd"
              />
            </div>

            <div>
              <label htmlFor="invoice-filter">Invoice number</label>
              <input
                id="invoice-filter"
                value={invoiceNumber}
                onChange={(event) => setInvoiceNumber(event.target.value)}
                placeholder="e.g. INV-001"
              />
            </div>
          </div>
        )}
      </form>

      {error && <div className="error-banner">{error}</div>}

      {hasSearched && !loading && !error && (
        <div className="search-results">
          <h3>{results.length} results found</h3>

          {results.length === 0 ? (
            <p>No matching documents found.</p>
          ) : (
            results.map((doc, index) => (
              <div className="search-result-item" key={doc.id || index}>
                <div>
                  <strong>
                    {doc.original_filename || doc.filename || "Document"}
                  </strong>
                  <p>{doc.status || doc.supplier_name || "Search match"}</p>
                </div>
              </div>
            ))
          )}
        </div>
      )}
    </section>
  );
}

export default SearchPanel;
