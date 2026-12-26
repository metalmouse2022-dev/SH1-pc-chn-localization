#!/usr/bin/env python3
"""
PS1 Silent Hill 1 镜像体检与无中间文件流式对比工具
适用于 SlickAmogus/sh1pc 简中移植前期排查（保护 SSD，零临时镜像写入）。

功能：
1. 检测镜像是否为 2352 字节原始扇区（Mode 2）还是 2048 字节 ISO；
2. 解析 ISO9660 Primary Volume Descriptor 与根目录，识别盘片区域/编号（SLUS-00707 / SLPM-86192 / SLES-01514 等）；
3. 列出关键文件（SYSTEM.CNF、主程序、SILENT.、HILL.）的 LBA 与大小；
4. 支持 --compare 模式，直接流式对比原版镜像与汉化版镜像的扇区差异，判断汉化补丁改动了哪些文件。
"""

import argparse
import json
import os
import re
import struct
import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple

KNOWN_DISCS = {
    "SLUS_007.07": ("NTSC-U (USA)", "Silent Hill (USA) - SLUS-00707"),
    "SLPM_861.92": ("NTSC-J (Japan)", "Silent Hill (Japan) - SLPM-86192"),
    "SLPM_864.98": ("NTSC-J (Japan)", "Silent Hill (Konami the Best) - SLPM-86498"),
    "SLPM_870.29": ("NTSC-J (Japan)", "Silent Hill (PSOne Books) - SLPM-87029"),
    "SCPS_453.80": ("NTSC-J (Asia)", "Silent Hill (Asia) - SCPS-45380"),
    "SLES_015.14": ("PAL (Europe)", "Silent Hill (Europe) - SLES-01514"),
}


def detect_sector_layout(fp) -> Tuple[int, int]:
    """检测扇区大小与用户数据偏移：(sector_size, data_offset)。"""
    # 检查 PVD (LBA 16) 的 "\x01CD001\x01" 标识
    candidates = [
        (2352, 24),  # Mode 2 Form 1 (PS1 标准 .bin)
        (2352, 16),  # Mode 1 Raw
        (2048, 0),   # 标准 .iso (缺少 XA/FMV 原始子通道)
        (2336, 8),   # Mode 2 无 Sync
    ]
    for sec_size, data_off in candidates:
        pos = 16 * sec_size + data_off
        fp.seek(pos)
        header = fp.read(7)
        if header == b"\x01CD001\x01":
            return sec_size, data_off
    raise ValueError("无法识别 ISO9660 卷描述符（LBA 16 未找到 CD001 标识），请检查镜像是否损坏或为压缩格式（如 .chd/.pbp）。")


def read_sector_data(fp, lba: int, sec_size: int, data_off: int) -> bytes:
    fp.seek(lba * sec_size + data_off)
    return fp.read(2048)


def parse_root_directory(fp, sec_size: int, data_off: int) -> Tuple[Dict, List[Dict]]:
    pvd = read_sector_data(fp, 16, sec_size, data_off)
    volume_id = pvd[40:72].decode("ascii", errors="replace").strip()
    root_record = pvd[156:190]
    root_lba = struct.unpack("<I", root_record[2:6])[0]
    root_size = struct.unpack("<I", root_record[10:14])[0]

    dir_data = bytearray()
    num_sectors = (root_size + 2047) // 2048
    for i in range(num_sectors):
        dir_data.extend(read_sector_data(fp, root_lba + i, sec_size, data_off))

    files: List[Dict] = []
    offset = 0
    while offset < len(dir_data):
        rec_len = dir_data[offset]
        if rec_len == 0:
            # 跳到下一个 2048 字节扇区边界
            next_boundary = ((offset // 2048) + 1) * 2048
            if next_boundary >= len(dir_data):
                break
            offset = next_boundary
            continue
        rec = dir_data[offset : offset + rec_len]
        file_lba = struct.unpack("<I", rec[2:6])[0]
        file_size = struct.unpack("<I", rec[10:14])[0]
        flags = rec[25]
        name_len = rec[32]
        raw_name = rec[33 : 33 + name_len]
        offset += rec_len

        if raw_name in (b"\x00", b"\x01"):
            continue
        name = raw_name.decode("ascii", errors="replace").split(";")[0]
        files.append(
            {
                "name": name,
                "lba": file_lba,
                "size": file_size,
                "sectors": (file_size + 2047) // 2048,
                "is_dir": bool(flags & 0x02),
            }
        )

    meta = {
        "volume_id": volume_id,
        "sector_size": sec_size,
        "data_offset": data_off,
        "is_raw_2352": sec_size == 2352,
    }
    return meta, files


def read_file_bytes(fp, file_entry: Dict, sec_size: int, data_off: int, max_bytes: int = 4096) -> bytes:
    to_read = min(file_entry["size"], max_bytes)
    out = bytearray()
    sectors = (to_read + 2047) // 2048
    for i in range(sectors):
        out.extend(read_sector_data(fp, file_entry["lba"] + i, sec_size, data_off))
    return bytes(out[:to_read])


def inspect_image(image_path: Path) -> Dict:
    file_size = image_path.stat().st_size
    with image_path.open("rb") as fp:
        sec_size, data_off = detect_sector_layout(fp)
        meta, files = parse_root_directory(fp, sec_size, data_off)

        system_cnf_text = ""
        boot_exe = None
        for entry in files:
            if entry["name"].upper() == "SYSTEM.CNF":
                system_cnf_text = read_file_bytes(fp, entry, sec_size, data_off, 2048).decode(
                    "ascii", errors="replace"
                )
                m = re.search(r"cdrom:\\+([^\s;]+)", system_cnf_text, re.IGNORECASE)
                if m:
                    boot_exe = m.group(1).upper()
                break

    region, disc_desc = KNOWN_DISCS.get(boot_exe or "", ("Unknown / Custom", f"未收录编号 ({boot_exe})"))

    has_silent = any(f["name"].upper() == "SILENT." for f in files)
    has_hill = any(f["name"].upper() == "HILL." for f in files)

    warnings = []
    if sec_size != 2352:
        warnings.append("当前为非 2352 字节原始扇区镜像（如 2048 字节 ISO），sh1pc 读取 XA 语音或 FMV 可能会失败或静音。")
    if not (has_silent and has_hill):
        warnings.append("根目录未同时找到 SILENT. 与 HILL. 归档，请确认是否为标准 PS1 寂静岭1镜像。")

    return {
        "path": str(image_path.resolve()),
        "file_size_bytes": file_size,
        "total_sectors": file_size // sec_size,
        **meta,
        "boot_exe": boot_exe,
        "region": region,
        "disc_description": disc_desc,
        "system_cnf": system_cnf_text.strip(),
        "has_silent_and_hill": has_silent and has_hill,
        "root_files": files,
        "warnings": warnings,
    }


def compare_images(base_path: Path, mod_path: Path) -> Dict:
    base_info = inspect_image(base_path)
    mod_info = inspect_image(mod_path)

    if base_info["sector_size"] != mod_info["sector_size"]:
        return {
            "error": f"扇区大小不一致：{base_info['sector_size']} vs {mod_info['sector_size']}，无法直接扇区对比。",
            "base": base_info,
            "mod": mod_info,
        }

    sec_size = base_info["sector_size"]
    data_off = base_info["data_offset"]
    min_sectors = min(base_info["total_sectors"], mod_info["total_sectors"])

    # 建立 LBA -> 文件名映射（基于原版根目录）
    lba_ranges = []
    for f in base_info["root_files"]:
        if not f["is_dir"] and f["sectors"] > 0:
            lba_ranges.append((f["lba"], f["lba"] + f["sectors"] - 1, f["name"]))

    def locate_file(lba: int) -> str:
        for start, end, name in lba_ranges:
            if start <= lba <= end:
                return name
        return "<UNMAPPED_OR_SUBAREA>"

    changed_by_file: Dict[str, int] = {}
    diff_ranges: List[Dict] = []
    cur_range = None

    with base_path.open("rb") as f1, mod_path.open("rb") as f2:
        for lba in range(min_sectors):
            s1 = read_sector_data(f1, lba, sec_size, data_off)
            s2 = read_sector_data(f2, lba, sec_size, data_off)
            if s1 != s2:
                fname = locate_file(lba)
                changed_by_file[fname] = changed_by_file.get(fname, 0) + 1
                if cur_range and cur_range["file"] == fname and cur_range["end_lba"] + 1 == lba:
                    cur_range["end_lba"] = lba
                    cur_range["count"] += 1
                else:
                    if cur_range:
                        diff_ranges.append(cur_range)
                    cur_range = {"file": fname, "start_lba": lba, "end_lba": lba, "count": 1}
        if cur_range:
            diff_ranges.append(cur_range)

    exe_modified = bool(base_info["boot_exe"] and base_info["boot_exe"] in changed_by_file)
    hints = []
    if exe_modified:
        hints.append(
            f"检测到主可执行文件 {base_info['boot_exe']} 发生改动！由于 sh1pc 编译自 C 源码且不执行 PS1 MIPS 代码，"
            "汉化盘若在主程序内植入了字库钩子或指针重定向，必须在 sh1pc 的 C 代码层重新实现。"
        )
    if "SILENT." in changed_by_file or "HILL." in changed_by_file:
        hints.append("检测到 SILENT./HILL. 资产区改动，可直接按偏移提取汉化文本/字库/贴图。")

    return {
        "base_disc": base_info["disc_description"],
        "mod_disc": mod_info["disc_description"],
        "compared_sectors": min_sectors,
        "sector_count_diff": mod_info["total_sectors"] - base_info["total_sectors"],
        "changed_sectors_by_file": changed_by_file,
        "exe_modified": exe_modified,
        "porting_hints": hints,
        "diff_ranges_preview": diff_ranges[:50],
        "total_diff_ranges": len(diff_ranges),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="PS1 Silent Hill 1 镜像体检与流式对比工具")
    parser.add_argument("image", help="要体检的 PS1 镜像路径（.bin / .iso）")
    parser.add_argument("--compare", help="可选：与另一份镜像（如汉化版）做流式扇区对比，不生成中间文件")
    parser.add_argument("--out", help="可选：将 JSON 报告写入指定绝对路径")
    args = parser.parse_args()

    img1 = Path(args.image)
    if not img1.exists():
        print(f"[ERROR] 文件不存在: {img1}", file=sys.stderr)
        return 1

    if args.compare:
        img2 = Path(args.compare)
        if not img2.exists():
            print(f"[ERROR] 对比文件不存在: {img2}", file=sys.stderr)
            return 1
        result = compare_images(img1, img2)
    else:
        result = inspect_image(img1)

    output_str = json.dumps(result, ensure_ascii=False, indent=2)
    if args.out:
        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(output_str, encoding="utf-8")
        print(f"[OK] 报告已写入: {out_path.resolve()}")
    else:
        print(output_str)
    return 0


if __name__ == "__main__":
    sys.exit(main())
