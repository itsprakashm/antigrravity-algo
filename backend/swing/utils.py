
import logging
import sys
from datetime import datetime, timedelta
from dateutil.relativedelta import relativedelta

def setup_logger(name="swing_ingestion", log_file="swing_ingestion.log"):
    """Configure logger for cron execution"""
    logger = logging.getLogger(name)
    logger.setLevel(logging.INFO)
    
    formatter = logging.Formatter(
        '%(asctime)s - %(levelname)s - [%(filename)s:%(lineno)d] - %(message)s'
    )
    
    # Console Handler
    ch = logging.StreamHandler(sys.stdout)
    ch.setFormatter(formatter)
    logger.addHandler(ch)
    
    # File Handler
    fh = logging.FileHandler(log_file)
    fh.setFormatter(formatter)
    logger.addHandler(fh)
    
    return logger

class DateChunker:
    """Helper to split large date ranges into smaller API-friendly chunks"""
    
    @staticmethod
    def get_yearly_chunks(start_date, end_date):
        """
        Split range into 1-year chunks.
        Adjusts slightly to ensure continuity.
        """
        chunks = []
        current = start_date
        while current < end_date:
            next_year = current + relativedelta(years=1)
            chunk_end = min(next_year, end_date)
            
            # Subtract 1 day from end if it's not the final end, 
            # OR just use exact dates if API is inclusive/exclusive. 
            # Angel API is inclusive 'fromdate' and 'todate'.
            # To avoid overlaps, we should be careful. 
            # But usually receiving duplicate 1 day is better than missing. 
            # We handle duplicates in DB via UNIQUE constraint.
            
            chunks.append((current, chunk_end))
            current = chunk_end + timedelta(days=1) # Start next chunk from next day
            
        return chunks
