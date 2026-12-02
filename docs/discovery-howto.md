# Dropbox map: how to run it (one page)

A list of names, folders, sizes and dates from the firm's Dropbox. It never opens or downloads a file. The list stays
on this laptop. Needs Python 3.11 or newer; nothing to install.

## 1. The firm's admin makes a read-only key (5 minutes)

1. Go to dropbox.com/developers/apps and choose **Create app**.
2. Choose **Scoped access**, then **Full Dropbox**. Name it, for example `discovery-map-<firm>`.
3. Open the **Permissions** tab. Tick **files.metadata.read** only. Untick everything else. Click **Submit**.
4. Open the **Settings** tab. Under **Generated access token**, click **Generate**. This is the key.
5. Do not email or save the key. Paste it straight into the prompt in step 2. It lasts about 4 hours.

## 2. Trial on one folder first

```
python3 tools/dropbox_map.py scan --path "/Jobs/2021" --out trial.sqlite
python3 tools/dropbox_map.py ask jobs --db trial.sqlite
```

It asks for the key (typing is hidden), prints progress, and ends with a check: files, folders, GB, counts by type,
and the share it could not classify.

## 3. The whole Dropbox

```
python3 tools/dropbox_map.py scan --out registry.sqlite
```

Keep `registry.sqlite` on this laptop or in the firm's own Dropbox. Never in our repo or our storage.

## 4. Look at it

```
python3 tools/dropbox_map.py ask jobs                      # jobs with drawings and a take-off
python3 tools/dropbox_map.py ask types                     # counts by type and year
python3 tools/dropbox_map.py ask largest --depth 2         # biggest folders
python3 tools/dropbox_map.py ask files --type drawing --job J-101
python3 tools/dropbox_map.py mark "/Jobs/J-101/Take-off.xlsx" --golden    # a golden-set candidate
python3 tools/dropbox_map.py ask golden
```

## 5. Fit the rules to the firm's naming

```
python3 tools/dropbox_map.py rules rules.json      # writes the defaults
# edit rules.json: add a document type rule, a job pattern, or set "job_depth": 2 for /Jobs/<year>/<job>/
python3 tools/dropbox_map.py classify --rules rules.json
```

## If it stops

- **Stopped, or the laptop slept, or you pressed Ctrl+C:** run the same command again. It carries on from where it
  stopped.
- **"The key was refused or has expired":** make a new key (step 1.4) and run the same command again.
- **"Dropbox says slow down":** nothing to do. It waits and carries on.
- **"Dropbox reset the listing":** run again with `--fresh`.
- **"That folder was not found":** check `--path`. It starts with `/` and matches the Dropbox folder name.
- **Team folders missing:** the firm uses a team space. Ask the admin for the team's root namespace id and add
  `--namespace <id>`.
- **"CERTIFICATE_VERIFY_FAILED" on a Mac:** run `Install Certificates.command` in the Python folder in Applications.
