# Running ArtPair on Colab

Run these as separate cells in a CPU runtime. First add a Colab secret named `SUBQ_API_KEY` using the key icon in the left sidebar, and give this notebook access to it.

**1. Clone**

```python
!git clone https://github.com/JamesPaynter/artpair
%cd artpair
```

**2. Install.** fastembed downloads the small `BAAI/bge-small-en-v1.5` model the first time condition B runs.

```python
!pip install -q httpx numpy fastembed
```

**3. API key.** This reads the secret into the environment and never prints it.

```python
import os
from google.colab import userdata
os.environ["SUBQ_API_KEY"] = userdata.get("SUBQ_API_KEY")
```

**4. Offline tests**

```python
!make test
```

**5. Dry run.** This builds every prompt and prints token counts, B retrievability and a cost estimate. It makes no API calls.

```python
!make dry-run
```

**6. Tune split, 5 applications.** Condition A runs first, then B. The first A call sends about 2.8M tokens and can take a few minutes. Later A calls hit the prompt cache.

```python
!make tune
```

**7. Eval split, 25 applications, A then B**

```python
!make eval
```

**8. Summary**

```python
!make summary
from IPython.display import Markdown
Markdown(open("runs/eval/summary.md").read())
```

**9. Optional: keep the evidence.** The archived responses in `runs/` are lost when the runtime is recycled, so download them.

```python
!zip -qr runs.zip runs
from google.colab import files
files.download("runs.zip")
```

Reruns are free. An identical request replays from `runs/savant/` without calling the API. If a call failed twice, delete its `runs/savant/<condition>-<app>-*` directories and rerun to try again.
