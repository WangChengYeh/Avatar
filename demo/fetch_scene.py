"""The scenes' CC0 scans from Poly Haven (textures, models, skies) into assets/scene: not in the repo (size).
    python3 demo/fetch_scene.py            # what is there already is kept; --list: only the sizes"""
import concurrent.futures as cf, json, os, sys, time, urllib.request
TO = os.environ.get('SCENE_ASSETS') or os.path.join(os.path.dirname(os.path.abspath(__file__)), 'assets', 'scene')
TEX = '''forest_ground_04 bark_brown_02 mossy_rock forest_leaves_03 leafy_grass mossy_cobblestone pine_bark
stone_tiles_02 dark_wooden_planks grey_roof_tiles medieval_wood lacquered_cherry_wood red_brick_03
snow_02 rock_face_03 rubber_tiles wood_floor factory_brick painted_concrete brushed_concrete
oak_veneer_01 herringbone_parquet marble_01 rough_linen wool_boucle white_plaster_02 wood_floor_deck granite_tile brown_leather
coast_sand_01 damp_beach_sand palm_bark velour_velvet dirty_carpet metal_plate black_painted_planks'''.split()
MODELS = '''fern_02 rock_moss_set_01 rock_moss_set_02 tree_stump_01 root_cluster_01 dead_tree_trunk shrub_03 shrub_04 shrub_sorrel_01 nettle_plant periwinkle_plant
chinese_armchair chinese_cabinet chinese_chandelier chinese_console_table chinese_screen_panels chinese_stool chinese_tea_table wooden_lantern_01 wooden_barrels_01 wooden_crate_01 wicker_basket_01
wooden_stool_01 tea_set_01 wooden_bucket_02 antique_ceramic_vase_01 ceramic_vase_01 katana_stand_01 boulder_01 rock_face_01
sofa_03 modern_arm_chair_01 modern_coffee_table_02 potted_plant_01 potted_plant_02 potted_plant_04 pachira_aquatica_01 throw_pillows_01 modern_ceiling_lamp_01 dining_table dining_chair_02
electric_stove outdoor_table_chair_set_01 wall_clock calathea_orbifolia_01 planter_box_01 modern_wooden_cabinet food_lime_01 food_pomegranate_01 wine_bottles_01
lifebuoy namaqualand_boulder_03 wooden_picnic_table lambis_shell plastic_crate_01 modular_wooden_pier shrub_02 ocean_buoy
boombox ceiling_fan hanging_industrial_lamp metal_trash_can steel_frame_shelves_01 modular_airduct_circular_01 flood_lights Chandelier_01'''.split()
SKIES = 'kloppenheim_02_puresky moonless_golf studio_small_03 snowy_forest_path_01 photo_studio_loft_hall'.split()


def ask(url):
    return json.load(urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'scene-fetch/1.0'}), timeout=60))


def wanted(name, kind):
    f = ask('https://api.polyhaven.com/files/' + name)
    if kind == 'sky':
        h = f['hdri']['1k']['hdr']; return [(f'sky/{name}.hdr', h['url'], h['size'])]
    if kind == 'model':
        g = f['gltf']['1k']['gltf']; out = [(f'model/{name}/{name}.gltf', g['url'], g['size'])]
        return out + [(f'model/{name}/{p}', v['url'], v['size']) for p, v in g['include'].items()]
    out = []
    for k, short in (('Diffuse', 'diff'), ('nor_gl', 'nor'), ('arm', 'arm')):
        if k in f:
            r = f[k]['1k']['jpg']; out.append((f'tex/{name}_{short}.jpg', r['url'], r['size']))
    return out


def get(job):
    rel, url, size = job; dest = os.path.realpath(os.path.join(TO, rel))
    if not dest.startswith(os.path.realpath(TO) + os.sep) or not url.startswith('https://dl.polyhaven.org/'):
        raise ValueError('not a place for a scan: ' + rel + ' ' + url)
    if not os.path.exists(dest) or os.path.getsize(dest) != size:
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        for turn in range(4):
            try:
                data = urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'scene-fetch/1.0'}), timeout=300).read(); break
            except OSError:
                if turn == 3:
                    raise
                time.sleep(3)
        open(dest, 'wb').write(data)


def one(a):
    try:
        return a[0], wanted(*a)
    except Exception as e:
        return a[0], e


if __name__ == '__main__':
    with cf.ThreadPoolExecutor(6) as ex:
        got = list(ex.map(one, [(n, 'tex') for n in TEX] + [(n, 'model') for n in MODELS] + [(n, 'sky') for n in SKIES]))
    jobs = []
    for n, w in got:
        if isinstance(w, Exception):
            print('no', n, w); continue
        jobs += w; t = sum(x[2] for x in w)
        if t > 8e6:
            print(n, round(t / 1e6, 1), 'MB')
    print(len(jobs), 'files', round(sum(j[2] for j in jobs) / 1e6), 'MB')
    if '--list' not in sys.argv:
        with cf.ThreadPoolExecutor(6) as ex:
            list(ex.map(get, jobs))
        print('done')
