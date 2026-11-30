from batchd import state
from batchd.cache import open_cache
from batchd.journal import Journal

def run(queue, worker):
    st = state.load()
    cache = open_cache("state/cache.db")
    journal = Journal("state/accepted.log")
    for job in queue:
        journal.append(job.id.encode())
        queue.ack(job)
        if job.id in st["done"]:
            continue
        result = worker(job)
        cache.execute("insert or replace into results values (?, ?)", (job.id, result))
        cache.commit()
        st["done"].append(job.id)
        state.save(st)
