# Subtitle Translator

Translates SRT subtitle files and keeps every timing exactly the same.

Runs on your own computer with a free local model. No API key, no paid service.

## Set up

Install [Ollama](https://ollama.com) and Python 3.11 or newer, then:

```
ollama create local-ai -f Modelfile
pip install -r requirements.txt
```

If your computer is slow, set the environment variable `OLLAMA_TIMEOUT` to the number of seconds to wait
for a reply. Without it, that is 300.

## Use it

```
python subtitles.py example/kitchen.srt Urdu
python subtitles.py movie.srt Urdu
python subtitles.py movie.srt --shift 1.5            # lines come 1.5 seconds later, no model needed
python subtitles.py movie.srt --speed 0.959          # for lines that come later and later
python subtitles.py movie.srt --fix                  # puts lines in order and removes overlaps
python subtitles.py movie.srt --with movie.urdu.srt  # both languages on the screen
python subtitles.py part1.srt --join part2.srt 3120  # part 2 starts 3120 seconds into the film
python subtitles.py movie.srt --text                 # only the words, to read or search
python subtitles.py movie.urdu.srt --check           # lines that are too fast, too long or overlap
python subtitles.py old-movie.srt Urdu cp1252     # an older file that is not UTF-8
```

It also reads `.vtt` files from websites. A translation is always an `.srt` file.
Use `--vtt` to turn it into a `.vtt` file for a web page.

## How it works

1. The file is split into captions, and the timings are set aside so the model never sees them.
2. Captions are translated ten at a time, so nearby lines give context.
3. Every caption is checked off by number. Missed ones are tried again one by one.
4. Any that still fail stay in the original language, and you are told which.
5. An earlier translation is never overwritten, so your own corrections are safe.

## Limits

- Quality depends on the language. Small models are weaker at Urdu than at major European languages.
- Translate only files you have the right to use.
- The automated tests (`pytest`) use a stand-in for the model. Answer quality with a real model
  has not been measured.
