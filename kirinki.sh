#!/usr/bin/env bash
set -euo pipefail
cd work
rev=cafd4191917b27dcaf65d9595231d7e828ff85bd
if [ ! -d kirinki/.git ];then
 git init -q kirinki
 git -C kirinki fetch --depth=1 https://github.com/Feanor-Labs/kirinki "$rev"
fi
git -C kirinki checkout --detach "$rev"
fetch(){
 curl -fsSL --retry 3 "https://huggingface.co/FeanorLabs/Kirinki-$1/resolve/$2/portable/$3.zip" -o "$1.zip"
 unzip -p "$1.zip" '*.kbin' > "$1.kbin"
}
fetch 110M 8ac5740cafdc1a3b3dbb1d7af26cead32ed9e716 kirinki-110m-v2-719d142a0191ac46
fetch Global 89ee3f888432076d31830bc5373405cdd62b317a kirinki-global-v1
echo "2fb22bebc06c4b0a3a999cd9a12eb2ca34da75677db4b004b38954c83963554f  110M.kbin" | shasum -a 256 -c -
echo "d306e155b15787e1377e360eee16c978c4688ed9dd666cf6cd9229a87d32049e  Global.kbin" | shasum -a 256 -c -
clang++ -O3 -DNDEBUG -fPIC -march=armv8.2-a+fp16+dotprod -dynamiclib -std=c++20 -Ikirinki/cpp/include -Ikirinki/cpp/src kirinki/cpp/src/*.cpp ../kirinki.cpp -o kirinki.dylib
