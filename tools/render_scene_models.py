"""Recover people embedded in map effects rather than CharacterInstance records."""
import UnityPy

from character_model_sources import ASSETS, OUT, ROOT, save
from render_portrait_models import collect_meshes, prefab, render_meshes, slug


def descend(go):
    yield go
    for _, pointer in go.m_Component:
        if pointer.type.name == 'Transform':
            for child in pointer.read().m_Children:
                yield from descend(child.read().m_GameObject.read())


def main():
    result = []
    groups = [
        ('Seattle', 'CrowdBarrelFire', ['Dummy', 'HumanFemaleHomelessPoncho', 'HumanMaleHomelessJacket']),
        ('Seattle', 'CrowdUmbrellaMed', ['crowd_umbrella_med']),
        ('Seattle', 'CrowdUmbrellaLarge', ['npc_umbrellapeople_8']),
        ('HongKong', 'CivilianSittingChair3', ['npc_elf_female_HKCivilian1_skinned']),
    ]
    for pack in ('Seattle', 'HongKong'):
        path = ASSETS / pack / (pack.lower() + '_vfx.assetbundle')
        env = UnityPy.load(str(path))
        for group_pack, group, children in groups:
            if group_pack != pack:
                continue
            go = prefab(env, group.lower())
            members = {child.m_Name: child for child in descend(go) if child.m_Name in children}
            for name in children:
                key = 'effect:' + group + '/' + name
                dest = OUT / 'models' / (slug(key) + '.png')
                r = render_meshes(collect_meshes(members[name]), dest, group + ' / ' + name)
                r.update(model=pack + ':VFX/' + group + '/' + name,
                         renderKey=key, file=str(dest.relative_to(ROOT)), bundle=str(path),
                         group=group, child=name)
                result.append(r)
                print('RENDERED', key, flush=True)
    save(OUT / 'crowd-models.json', result)


if __name__ == '__main__':
    main()
