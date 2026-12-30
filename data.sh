set -eu
cd work
fetch(){
 if [ ! -s "$1.parquet" ]; then
 curl --retry 3 -fsSL "https://huggingface.co/datasets/$2" -o "$1.part"
 mv "$1.part" "$1.parquet"
 fi
}
fetch ted sanchit-gandhi/tedlium-data/resolve/8083dbe64f82e17b6be070a02b9239e9b847b6ce/data/test-00000-of-00001-05350587dc944f81.parquet
fetch cv fixie-ai/common_voice_17_0/resolve/34f78a43893414e7b6e271ba94c1d5e05f18b239/en/test-00000-of-00019.parquet
for c in pt_br en_us; do fetch "$c" "google/fleurs/resolve/refs%2Fconvert%2Fparquet/$c/test/0000.parquet"; done
