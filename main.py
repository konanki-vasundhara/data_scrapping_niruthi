"""
FastAPI application for USDA PSD Data Extraction
"""
from fastapi import FastAPI, Query, HTTPException
from fastapi.responses import FileResponse
import logging
import os
import re
from datetime import datetime
from typing import List, Dict

from config import COUNTRIES, CURRENT_YEAR, MIN_YEAR, DOWNLOAD_DIR, get_all_commodity_names, COMMODITIES
from scraper import download_category, download_commodities

# Setup logging with debug level
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

app = FastAPI(
    title="USDA PSD Data Extractor",
    description="Extract USDA Production, Supply and Distribution data",
    version="8.0.0"
)

def _count_csv_rows(file_path: str) -> int:
    """Count rows in CSV file."""
    try:
        import csv
        with open(file_path, 'r', encoding='utf-8') as f:
            return sum(1 for _ in csv.reader(f))
    except Exception:
        return 0

def _get_file_info(file_path: str) -> dict:
    """Get file information."""
    if not os.path.exists(file_path):
        logger.warning(f"File not found: {file_path}")
        return {}
    
    try:
        file_size = os.path.getsize(file_path)
        row_count = _count_csv_rows(file_path)
        
        return {
            "filename": os.path.basename(file_path),
            "file_size_mb": round(file_size / (1024 * 1024), 3),
            "row_count": max(0, row_count - 1),  # Exclude header
            "download_url": f"/file/{os.path.basename(file_path)}"
        }
    except Exception as e:
        logger.error(f"Error getting file info for {file_path}: {e}")
        return {}

def _validate_params(country: str, start_year: int, end_year: int):
    """Validate common parameters."""
    if country not in COUNTRIES:
        raise HTTPException(400, detail=f"Invalid country code '{country}'. Available: {list(COUNTRIES.keys())}")
    
    if start_year > end_year:
        raise HTTPException(400, detail="start_year must be <= end_year")
    
    if not (MIN_YEAR <= start_year <= CURRENT_YEAR + 5):
        raise HTTPException(400, detail=f"start_year must be between {MIN_YEAR} and {CURRENT_YEAR + 5}")
    
    if not (MIN_YEAR <= end_year <= CURRENT_YEAR + 5):
        raise HTTPException(400, detail=f"end_year must be between {MIN_YEAR} and {CURRENT_YEAR + 5}")

def _validate_commodities(commodity_names: List[str]) -> tuple[List[str], List[Dict]]:
    """Validate commodity names and return valid ones with errors."""
    valid_commodities = []
    errors = []
    
    for commodity in commodity_names:
        if commodity in COMMODITIES:
            valid_commodities.append(commodity)
        else:
            errors.append({
                "commodity": commodity,
                "error": "Commodity not found in configuration",
                "status": "invalid"
            })
            logger.warning(f"Invalid commodity: {commodity}")
    
    return valid_commodities, errors

@app.get("/")
async def root():
    """API information"""
    return {
        "service": "USDA PSD Data Extractor",
        "version": "8.0.0",
        "endpoints": {
            "/": "API information",
            "/health": "Health check",
            "/commodities": "List all commodities",
            "/download/category": "Download by category",
            "/download/commodities": "Download specific commodities",
            "/download/all": "Download ALL commodities",
            "/file/{filename}": "Download CSV file",
            "/docs": "Interactive API docs (Swagger UI)",
            "/redoc": "Alternative API docs (ReDoc)"
        },
        "total_commodities": len(COMMODITIES)
    }

@app.get("/health")
async def health_check():
    """Health check endpoint."""
    files_count = 0
    file_list = []
    
    if os.path.exists(DOWNLOAD_DIR):
        csv_files = [f for f in os.listdir(DOWNLOAD_DIR) if f.endswith('.csv')]
        files_count = len(csv_files)
        file_list = csv_files[:10]  # Show first 10 files
    
    return {
        "status": "healthy",
        "files_count": files_count,
        "available_commodities": len(COMMODITIES),
        "download_dir": DOWNLOAD_DIR,
        "recent_files": file_list,
        "timestamp": datetime.now().isoformat()
    }

@app.get("/commodities")
async def list_commodities():
    """
    List all available commodities.
    """
    commodities = get_all_commodity_names()
    return {
        "total": len(commodities),
        "commodities": commodities
    }

@app.get("/download/category")
async def download_by_category(
    category: str = Query("peanut", description="Commodity category"),
    country: str = Query("IN", description="Country code"),
    start_year: int = Query(2015, ge=MIN_YEAR, le=CURRENT_YEAR + 5),
    end_year: int = Query(2026, ge=MIN_YEAR, le=CURRENT_YEAR + 5)
):
    """
    Download USDA PSD data for a commodity category.
    """
    _validate_params(country, start_year, end_year)
    
    try:
        logger.info(f"Downloading category '{category}' for {country} ({start_year}-{end_year})")
        
        file_path = download_category(category, country, start_year, end_year)
        
        if not os.path.exists(file_path):
            raise HTTPException(500, detail="File creation failed")
        
        file_info = _get_file_info(file_path)
        if not file_info:
            raise HTTPException(500, detail="Failed to get file information")
        
        response = {
            "status": "success",
            "category": category,
            "country": country,
            "country_name": COUNTRIES.get(country, country),
            "start_year": start_year,
            "end_year": end_year,
            "timestamp": datetime.now().isoformat()
        }
        response.update(file_info)
        
        return response
        
    except ValueError as e:
        raise HTTPException(400, detail=str(e))
    except Exception as e:
        logger.error(f"Category download failed: {e}", exc_info=True)
        raise HTTPException(500, detail=f"Failed to download data: {str(e)}")

@app.get("/download/commodities")
async def download_specific_commodities(
    commodities: List[str] = Query(..., description="List of commodity names to download"),
    country: str = Query("WORLD", description="Country code"),
    start_year: int = Query(2015, ge=MIN_YEAR, le=CURRENT_YEAR + 5),
    end_year: int = Query(2026, ge=MIN_YEAR, le=CURRENT_YEAR + 5)
):
    """
    Download USDA PSD data for specific commodities.
    Each commodity gets its own CSV file.
    """
    _validate_params(country, start_year, end_year)
    
    if not commodities:
        raise HTTPException(400, detail="No commodities specified")
    
    try:
        logger.info(f"Downloading {len(commodities)} commodities for {country}")
        
        # Validate commodities first
        valid_commodities, validation_errors = _validate_commodities(commodities)
        
        if not valid_commodities:
            raise HTTPException(400, detail=f"No valid commodities found. All commodities are invalid.")
        
        # Download valid commodities
        results = download_commodities(valid_commodities, country, start_year, end_year)
        
        # Combine validation errors with download results
        all_results = validation_errors + results
        
        # Calculate statistics and prepare response
        files_info = []
        failed_items = []
        
        for result in all_results:
            status = result.get("status", "unknown")
            
            if status == "success" and result.get("file_path"):
                file_info = _get_file_info(result["file_path"])
                if file_info:
                    files_info.append({
                        "commodity": result["commodity"],
                        **file_info
                    })
                else:
                    failed_items.append({
                        "commodity": result["commodity"],
                        "error": "Failed to get file information",
                        "status": "file_error"
                    })
            elif status in ["failed", "skipped", "invalid"]:
                failed_items.append({
                    "commodity": result["commodity"],
                    "error": result.get("error", "Unknown error"),
                    "status": status
                })
        
        # Count statistics
        counts = {
            "total": len(all_results),
            "successful": len(files_info),
            "failed": len([r for r in all_results if r.get("status") == "failed"]),
            "skipped": len([r for r in all_results if r.get("status") == "skipped"]),
            "invalid": len([r for r in all_results if r.get("status") == "invalid"]),
            "file_errors": len([r for r in all_results if r.get("status") == "success" and not _get_file_info(r.get("file_path", ""))])
        }
        
        # Determine overall status
        if counts["successful"] == counts["total"]:
            overall_status = "completed"
        elif counts["successful"] > 0:
            overall_status = "partial"
        else:
            overall_status = "failed"
        
        response = {
            "status": overall_status,
            "country": country,
            "country_name": COUNTRIES.get(country, country),
            "start_year": start_year,
            "end_year": end_year,
            **counts,
            "files": files_info,
            "timestamp": datetime.now().isoformat()
        }
        
        # Always include failed items for transparency
        if failed_items:
            response["failed_items"] = failed_items
            logger.warning(f"Download completed with {len(failed_items)} issues: {failed_items}")
        
        # Log detailed summary
        logger.info(f"Download summary: {counts['successful']} successful, {counts['failed']} failed, "
                   f"{counts['skipped']} skipped, {counts['invalid']} invalid")
        
        return response
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Commodities download failed: {e}", exc_info=True)
        raise HTTPException(500, detail=f"Failed to download commodities: {str(e)}")

@app.get("/download/all")
async def download_all_commodities(
    country: str = Query("WORLD", description="Country code"),
    start_year: int = Query(2015, ge=MIN_YEAR, le=CURRENT_YEAR + 5),
    end_year: int = Query(2026, ge=MIN_YEAR, le=CURRENT_YEAR + 5)
):
    """
    Download USDA PSD data for ALL commodities.
    """
    _validate_params(country, start_year, end_year)
    
    try:
        logger.info(f"Downloading ALL commodities for {country} ({start_year}-{end_year})")
        
        # Get all commodity names
        all_commodities = get_all_commodity_names()
        
        # Download all commodities
        results = download_commodities(all_commodities, country, start_year, end_year)
        
        # Calculate statistics and prepare response
        files_info = []
        failed_items = []
        
        for result in results:
            if result["status"] == "success" and result.get("file_path"):
                file_info = _get_file_info(result["file_path"])
                if file_info:
                    files_info.append({
                        "commodity": result["commodity"],
                        **file_info
                    })
                else:
                    failed_items.append({
                        "commodity": result["commodity"],
                        "error": "Failed to get file information",
                        "status": "file_error"
                    })
            elif result["status"] in ["failed", "skipped"]:
                failed_items.append({
                    "commodity": result["commodity"],
                    "error": result.get("error", "Unknown error"),
                    "status": result["status"]
                })
        
        counts = {
            "total": len(results),
            "successful": len(files_info),
            "failed": len([r for r in results if r["status"] == "failed"]),
            "skipped": len([r for r in results if r["status"] == "skipped"])
        }
        
        # Determine overall status
        if counts["successful"] == counts["total"]:
            overall_status = "completed"
        elif counts["successful"] > 0:
            overall_status = "partial"
        else:
            overall_status = "failed"
        
        response = {
            "status": overall_status,
            "country": country,
            "country_name": COUNTRIES.get(country, country),
            "start_year": start_year,
            "end_year": end_year,
            **counts,
            "files": files_info,
            "timestamp": datetime.now().isoformat()
        }
        
        # Include failed items for transparency
        if failed_items:
            response["failed_items"] = failed_items
            logger.warning(f"Download completed with {len(failed_items)} issues")
        
        return response
        
    except Exception as e:
        logger.error(f"All commodities download failed: {e}", exc_info=True)
        raise HTTPException(500, detail=f"Failed to download all commodities: {str(e)}")

@app.get("/file/{filename}")
async def get_file(filename: str):
    """Download a CSV file."""
    # Sanitize filename
    safe_filename = re.sub(r'[^\w\.\-]', '', filename)
    filepath = os.path.join(DOWNLOAD_DIR, safe_filename)
    
    if not os.path.exists(filepath):
        # Try to find the file with different encodings
        found = False
        for f in os.listdir(DOWNLOAD_DIR):
            if f.lower() == filename.lower() or f.lower() == safe_filename.lower():
                filepath = os.path.join(DOWNLOAD_DIR, f)
                found = True
                break
        
        if not found:
            raise HTTPException(404, detail=f"File not found: {filename}")
    
    try:
        return FileResponse(
            path=filepath,
            filename=os.path.basename(filepath),
            media_type='text/csv'
        )
    except Exception as e:
        logger.error(f"Error serving file {filename}: {e}")
        raise HTTPException(500, detail=f"Error serving file: {str(e)}")

# Clean old files on startup
def clean_old_files(days_old: int = 1):
    """Clean files older than specified days."""
    try:
        if not os.path.exists(DOWNLOAD_DIR):
            os.makedirs(DOWNLOAD_DIR, exist_ok=True)
            return
        
        from datetime import timedelta
        cutoff_time = datetime.now() - timedelta(days=days_old)
        
        for filename in os.listdir(DOWNLOAD_DIR):
            if filename.endswith('.csv'):
                filepath = os.path.join(DOWNLOAD_DIR, filename)
                try:
                    file_mtime = datetime.fromtimestamp(os.path.getmtime(filepath))
                    
                    if file_mtime < cutoff_time:
                        os.remove(filepath)
                        logger.info(f"Cleaned old file: {filename}")
                except Exception as e:
                    logger.warning(f"Could not check/remove file {filename}: {e}")
    except Exception as e:
        logger.warning(f"Failed to clean old files: {e}")

# Create downloads directory if it doesn't exist
os.makedirs(DOWNLOAD_DIR, exist_ok=True)

# Run cleanup on startup (clean files older than 1 day)
clean_old_files(days_old=1)

# Run the application
if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000, log_level="info")