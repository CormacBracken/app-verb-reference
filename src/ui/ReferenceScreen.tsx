import { useEffect, useReducer } from 'react';
import { ScrollView, Text, TextInput, Pressable, StyleSheet, View } from 'react-native';
import { StatusBar } from 'expo-status-bar';
import type { Application } from '../application/index.ts';
import type { BuildDefinition } from '../linguistic/contracts.ts';
import type { LocalizedText, TextKey } from '../text/index.ts';
import { groupDetailLines } from './presentation.ts';
export function ReferenceScreen({ application, build, text }: { application?: Application; build: BuildDefinition; text: LocalizedText }) {
  const [, render] = useReducer(n => n + 1, 0);
  useEffect(() => application?.subscribe(render), [application]);
  const state = application?.snapshot();
  const t = (key: TextKey) => text.get(key, state?.userLanguage ?? 'en');
  return <View style={styles.screen}>
    <StatusBar style="dark" />
    <Text style={styles.title}>{t('title')}</Text>
    <Text style={styles.fixture}>{t('fixture')}</Text>
    <TextInput testID="verb-search" accessibilityLabel={t('search')} placeholder={t('search')} style={styles.search}
      value={state?.query ?? ''} onChangeText={value => application?.setQuery(value)} autoCapitalize="none" />
    {state?.notice && <Text accessibilityRole="alert">{state.notice}</Text>}
    <ScrollView>
      {!state && <Text>{t('loading')}</Text>}
      {state?.entries.length === 0 && <Text>{t('empty')}</Text>}
      {state?.entries.map(entry => <View key={entry.id} style={styles.entry}>
        <Pressable testID={`entry-${entry.id}`} accessibilityRole="button" accessibilityState={{ expanded: state.expandedId === entry.id }}
          onPress={() => { void application?.toggleEntry(entry.id); }} style={styles.button}>
          <Text style={styles.verb}>{entry.infinitive}</Text>
          {entry.shortMeaning && <Text style={styles.meaning}>{entry.shortMeaning}</Text>}
        </Pressable>
        {state.expandedId === entry.id && <View style={styles.detail}>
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
      </View>)}
    </ScrollView>
  </View>;
}
const styles = StyleSheet.create({
  screen: { flex: 1, paddingHorizontal: 20, paddingTop: 48, paddingBottom: 24, backgroundColor: '#faf9f5' },
  title: { fontSize: 28, fontWeight: '700', color: '#173a38' },
  fixture: { fontSize: 13, color: '#635132', marginVertical: 12 },
  search: { padding: 14, borderWidth: 1, borderColor: '#617976', borderRadius: 8, marginBottom: 16 },
  entry: { borderBottomWidth: 1, borderColor: '#d0d9d5' }, button: { paddingVertical: 18 },
  verb: { fontSize: 21, color: '#173a38' }, detail: { paddingBottom: 20 },
  meaning: { fontSize: 14, color: '#4f615e', marginTop: 4 },
  heading: { fontSize: 16, fontWeight: '700', marginVertical: 12 },
  group: { backgroundColor: '#e9efec', padding: 12, marginBottom: 8, borderRadius: 6 },
  form: { fontSize: 19, fontWeight: '600', marginVertical: 4 },
});
