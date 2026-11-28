import { useEffect, useReducer } from 'react';
import { FlatList, Text, TextInput, Pressable, ScrollView, StyleSheet, View } from 'react-native';
import { StatusBar } from 'expo-status-bar';
import type { Application } from '../application/index.ts';
import type { BuildDefinition, Id } from '../linguistic/contracts.ts';
import type { LocalizedText, TextKey } from '../text/index.ts';
import { groupDetailLines } from './presentation.ts';

const sameIds = (left: readonly string[], right: readonly string[]) =>
  left.length === right.length && left.every(id => right.includes(id));
export function ReferenceScreen({ application, build, text }: { application?: Application; build: BuildDefinition; text: LocalizedText }) {
  const [, render] = useReducer(n => n + 1, 0);
  useEffect(() => application?.subscribe(render), [application]);
  const state = application?.snapshot();
  const t = (key: TextKey) => text.get(key, state?.userLanguage ?? 'en');
  const toggleCategory = (categoryId: Id) => {
    if (!state) return;
    const selected = new Set(state.preferences.categoryIds);
    if (selected.has(categoryId)) selected.delete(categoryId);
    else selected.add(categoryId);
    void application?.savePreferences({ ...state.preferences,
      categoryIds: build.categories.filter(category => selected.has(category.id)).map(category => category.id) });
  };
  return <View style={styles.screen}>
    <StatusBar style="dark" />
    <Text style={styles.title}>{t('title')}</Text>
    <Text style={styles.fixture}>{build.fixture ? t('fixture') : t('corpus')}</Text>
    <TextInput testID="verb-search" accessibilityLabel={t('search')} placeholder={t('search')} style={styles.search}
      value={state?.query ?? ''} onChangeText={value => application?.setQuery(value)} autoCapitalize="none" />
    {state && <View style={styles.settings}>
      <Text style={styles.settingsLabel}>{t('settings')}</Text>
      <ScrollView testID="settings-scroll" style={styles.settingsScroll} nestedScrollEnabled>
        <Text style={styles.settingLabel}>{t('profile')}</Text>
        <View style={styles.choices}>
          {build.profiles.map(profile => {
            const selected = state.preferences.profileId === profile.id;
            return <Pressable key={profile.id} testID={`profile-${profile.id}`} accessibilityRole="button"
              accessibilityState={{ selected }} onPress={() => { void application?.savePreferences({
                ...state.preferences, profileId: profile.id }); }}
              style={[styles.choice, selected && styles.choiceSelected]}>
              <Text style={[styles.choiceText, selected && styles.choiceTextSelected]}>{t(profile.headingKey as TextKey)}</Text>
            </Pressable>;
          })}
        </View>
        <Text style={styles.settingLabel}>{t('tenses')}</Text>
        <View style={styles.choices}>
          {build.presets.map(preset => {
            const selected = sameIds(state.preferences.categoryIds, preset.categoryIds);
            const label = preset.id === 'es:all' ? t('allTenses') : t('commonTenses');
            return <Pressable key={preset.id} testID={`preset-${preset.id}`} accessibilityRole="button"
              accessibilityState={{ selected }} onPress={() => { void application?.savePreferences({
                ...state.preferences, categoryIds: [...preset.categoryIds] }); }}
              style={[styles.choice, selected && styles.choiceSelected]}>
              <Text style={[styles.choiceText, selected && styles.choiceTextSelected]}>{label}</Text>
            </Pressable>;
          })}
          <Pressable testID="toggle-glosses" accessibilityRole="button"
            accessibilityState={{ checked: state.preferences.showGlosses }}
            onPress={() => { void application?.savePreferences({
              ...state.preferences, showGlosses: !state.preferences.showGlosses }); }}
            style={[styles.choice, state.preferences.showGlosses && styles.choiceSelected]}>
            <Text style={[styles.choiceText, state.preferences.showGlosses && styles.choiceTextSelected]}>
              {state.preferences.showGlosses ? t('hideGlosses') : t('showGlosses')}
            </Text>
          </Pressable>
        </View>
        <Text style={styles.settingLabel}>{t('individualTenses')}</Text>
        <View style={styles.choices}>
          {build.categories.map(category => {
            const selected = state.preferences.categoryIds.includes(category.id);
            return <Pressable key={category.id} testID={`category-${category.id}`} accessibilityRole="button"
              accessibilityState={{ selected }} onPress={() => toggleCategory(category.id)}
              style={[styles.choice, selected && styles.choiceSelected]}>
              <Text style={[styles.choiceText, selected && styles.choiceTextSelected]}>{t(category.headingKey as TextKey)}</Text>
            </Pressable>;
          })}
        </View>
        {state.preferences.categoryIds.length === 0 && <Text style={styles.settingNote}>{t('noCategories')}</Text>}
      </ScrollView>
    </View>}
    {state?.notice && <Text accessibilityRole="alert">{state.notice}</Text>}
    <FlatList style={styles.list} data={state?.entries ?? []} keyExtractor={entry => entry.id}
      extraData={state} initialNumToRender={12} maxToRenderPerBatch={12} windowSize={7}
      removeClippedSubviews
      ListEmptyComponent={!state ? <Text>{t('loading')}</Text> : <Text>{t('empty')}</Text>}
      renderItem={({ item: entry }) => <View style={styles.entry}>
        <Pressable testID={`entry-${entry.id}`} accessibilityRole="button" accessibilityState={{ expanded: state?.expandedId === entry.id }}
          onPress={() => { void application?.toggleEntry(entry.id); }} style={styles.button}>
          <Text style={styles.verb}>{entry.infinitive}</Text>
          {entry.shortMeaning && <Text style={styles.meaning}>{entry.shortMeaning}</Text>}
        </Pressable>
        {state?.expandedId === entry.id && <View style={styles.detail}>
          {state.status === 'loading' && <Text>{t('loading')}</Text>}
          {state.status === 'error' && <Text accessibilityRole="alert">{t('loadError')}</Text>}
          {state.status === 'ready' && state.groups.length === 0 && <Text>{t('noForms')}</Text>}
          {build.categories.map(category => {
            const groups = state.groups.filter(group => group.categoryId === category.id);
            return groups.length > 0 && <View key={category.id}>
              <Text accessibilityRole="header" style={styles.heading}>{t(category.headingKey as TextKey)}</Text>
              {groups.map(group => <View key={group.cells[0]?.id} style={styles.group}>
                {group.alternatives.length > 0 && <Text style={styles.form}>{group.alternatives.join(' · ')}</Text>}
                {groupDetailLines(group, build.subjects, state.preferences.showGlosses)
                  .map(line => <Text key={line.key}>{line.text}</Text>)}
              </View>)}
            </View>;
          })}
        </View>}
      </View>} />
  </View>;
}
const styles = StyleSheet.create({
  screen: { flex: 1, paddingHorizontal: 20, paddingTop: 48, paddingBottom: 24, backgroundColor: '#faf9f5' },
  title: { fontSize: 28, fontWeight: '700', color: '#173a38' },
  fixture: { fontSize: 13, color: '#635132', marginVertical: 12 },
  search: { padding: 14, borderWidth: 1, borderColor: '#617976', borderRadius: 8, marginBottom: 12 },
  list: { flex: 1 },
  settings: { backgroundColor: '#eef2ef', borderRadius: 8, padding: 12, marginBottom: 12 },
  settingsScroll: { maxHeight: 224 },
  settingsLabel: { fontSize: 15, fontWeight: '700', color: '#173a38', marginBottom: 6 },
  settingLabel: { fontSize: 12, fontWeight: '600', color: '#4f615e', marginTop: 4 },
  settingNote: { fontSize: 12, color: '#4f615e', marginTop: 4 },
  choices: { flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginTop: 4, marginBottom: 4 },
  choice: { borderWidth: 1, borderColor: '#8a9c98', borderRadius: 16, paddingVertical: 7, paddingHorizontal: 12 },
  choiceSelected: { backgroundColor: '#173a38', borderColor: '#173a38' },
  choiceText: { fontSize: 12, color: '#173a38' },
  choiceTextSelected: { color: '#ffffff' },
  entry: { borderBottomWidth: 1, borderColor: '#d0d9d5' }, button: { paddingVertical: 18 },
  verb: { fontSize: 21, color: '#173a38' }, detail: { paddingBottom: 20 },
  meaning: { fontSize: 14, color: '#4f615e', marginTop: 4 },
  heading: { fontSize: 16, fontWeight: '700', marginVertical: 12 },
  group: { backgroundColor: '#e9efec', padding: 12, marginBottom: 8, borderRadius: 6 },
  form: { fontSize: 19, fontWeight: '600', marginVertical: 4 },
});
