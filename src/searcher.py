"""
Search interface for querying the crawler's inverted index.
Applies relevance heuristics and ranks results safely.
"""

from typing import List, Dict, Any
import copy
import shared

class QueryEngine:
    """
    Engine to parse user queries, look up the inverted index,
    calculate relevancy scores, and return ranked results.
    """

    def search(self, keyword: str) -> List[Dict[str, Any]]:
        """
        Search for a phrase (multi-word) in the crawled data.
        Performs a set intersection on URLs that contain ALL search words.
        """
        clean_keyword = keyword.lower().strip()
        # Split into alphanumeric words
        words = [w for w in clean_keyword.split() if w.isalnum()]
        
        if not words:
            return []
            
        # --- CRITICAL LOCKING LOGIC ---
        with shared.index_lock:
            # Check if ALL words exist in the index
            for w in words:
                if w not in shared.inverted_index:
                    return []  # Intersection is empty if any word is completely missing
            
            # 1. Get exact intersection of URLs that contain ALL words
            intersected_urls = set(shared.inverted_index[words[0]].keys())
            for w in words[1:]:
                intersected_urls.intersection_update(shared.inverted_index[w].keys())
                
            if not intersected_urls:
                return []
            
            # 2. Extract specific keyword mappings only for the intersected URLs
            results_data = {w: {} for w in words}
            for w in words:
                for url in intersected_urls:
                    # Safe copy just for relevant exact hits
                    results_data[w][url] = copy.deepcopy(shared.inverted_index[w][url])
        # IMMEDIATELY released shared.index_lock
        
        # --- Multi-Word Relevancy Math ---
        ranked_results: List[Dict[str, Any]] = []
        
        for url in intersected_urls:
            total_freq = 0
            any_in_title = False
            origin_url = ""
            depth = 0
            
            # Combine frequencies and metrics from all matching words on this URL
            for w in words:
                data = results_data[w][url]
                total_freq += data.get("freq", 0)
                if data.get("in_title", False):
                    any_in_title = True
                
                # Origin and depth are identical across the same URL
                origin_url = data.get("origin", "")
                depth = data.get("depth", 0)
                
            # Relevancy heuristic from PRD (applied contextually across summed phrase):
            score = (total_freq + (50 if any_in_title else 0)) / (depth + 1)
            
            result_item = {
                "url": url,
                "origin_url": origin_url,
                "depth": depth,
                "freq": total_freq,
                "in_title": any_in_title,
                "score": score
            }
            ranked_results.append(result_item)
            
        # Sort the list in descending order based on 'score'
        ranked_results.sort(key=lambda x: x["score"], reverse=True)
        
        return ranked_results
