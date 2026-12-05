package com.geotree.app.feature.leafassessment

import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.KeyboardArrowRight
import androidx.compose.material.icons.filled.Search
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TopAppBar
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.geotree.app.R
import com.geotree.app.feature.help.HelpIcon
import com.geotree.app.feature.help.HelpTopic

private val LeafIvory = Color(0xFFF5F1E6)
private val LeafSurface = Color(0xFFFFFDF7)
private val LeafForest = Color(0xFF173D2B)
private val LeafBody = Color(0xFF62665F)
private val LeafSage = Color(0xFFA8C58A)
private val LeafPaleSage = Color(0xFFE7EED7)
private val LeafDivider = Color(0xFFDED9C9)

/** Leaf tab root: educational overview and the three existing condition destinations. */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun LeafConditionGuideScreen(onOpenCondition: (LeafCondition) -> Unit, onOpenGuide: () -> Unit) {
    Scaffold(
        topBar = {
            TopAppBar(
                title = { Text("Leaf Conditions", color = LeafForest, fontWeight = FontWeight.SemiBold) },
                actions = { HelpIcon(HelpTopic.LEAF, onOpenGuide = onOpenGuide) },
            )
        },
        containerColor = LeafIvory,
    ) { padding ->
      Box(Modifier.fillMaxSize().background(LeafIvory)) {
        Image(
            painter = painterResource(R.drawable.vane_leaf_detail_botanical_background),
            contentDescription = null,
            contentScale = ContentScale.Crop,
            modifier = Modifier.fillMaxSize(),
            alpha = 0.25f,
        )
        LazyColumn(
            modifier = Modifier
                .fillMaxSize()
                .padding(padding)
                .navigationBarsPadding()
                .testTag("leaf_condition_guide"),
            contentPadding = androidx.compose.foundation.layout.PaddingValues(
                start = 16.dp,
                top = 8.dp,
                end = 16.dp,
                bottom = 20.dp,
            ),
            verticalArrangement = Arrangement.spacedBy(16.dp),
        ) {
            item { GuideHero() }
            item {
                Column(verticalArrangement = Arrangement.spacedBy(3.dp)) {
                    Text(
                        "Common Leaf Conditions",
                        style = MaterialTheme.typography.titleLarge.copy(fontSize = 20.sp, lineHeight = 25.sp),
                        color = LeafForest,
                        fontWeight = FontWeight.SemiBold,
                    )
                    Text(
                        "Compare visible signs and note what you observe in the field.",
                        style = MaterialTheme.typography.bodyMedium,
                        color = LeafBody,
                    )
                }
            }
            items(LeafGuide.conditions.size, key = { LeafGuide.conditions[it].condition.key }) { index ->
                val info = LeafGuide.conditions[index]
                ConditionCard(info = info, onClick = { onOpenCondition(info.condition) })
            }
        }
      }
    }
}

@Composable
private fun GuideHero() {
    val shape = RoundedCornerShape(20.dp)
    Box(
        modifier = Modifier
            .fillMaxWidth()
            .height(194.dp)
            .clip(shape)
            .testTag("leaf_guide_hero"),
    ) {
        Image(
            painter = painterResource(R.drawable.leaf_field_hero),
            contentDescription = "Hand holding a tamarind compound leaf in an orchard",
            contentScale = ContentScale.Crop,
            modifier = Modifier.fillMaxSize(),
        )
        Box(
            Modifier
                .fillMaxSize()
                .background(
                    Brush.verticalGradient(
                        0f to Color.Transparent,
                        0.36f to Color(0x140B2418),
                        1f to Color(0xE6173D2B),
                    ),
                ),
        )
        Surface(
            color = LeafForest.copy(alpha = 0.78f),
            contentColor = Color.White,
            shape = CircleShape,
            modifier = Modifier.align(Alignment.TopEnd).padding(12.dp),
        ) {
            Row(
                modifier = Modifier.padding(horizontal = 10.dp, vertical = 6.dp),
                verticalAlignment = Alignment.CenterVertically,
            ) {
                Icon(Icons.Default.Search, contentDescription = null, modifier = Modifier.size(14.dp))
                Spacer(Modifier.width(5.dp))
                Text("FIELD GUIDE", style = MaterialTheme.typography.labelSmall, fontWeight = FontWeight.SemiBold)
            }
        }
        Column(
            modifier = Modifier.align(Alignment.BottomStart).padding(horizontal = 16.dp, vertical = 14.dp),
            verticalArrangement = Arrangement.spacedBy(3.dp),
        ) {
            Text(
                "Tamarind Leaf Guide",
                style = MaterialTheme.typography.headlineSmall.copy(fontSize = 24.sp, lineHeight = 30.sp),
                color = Color.White,
                fontWeight = FontWeight.Bold,
            )
            Text(
                "Learn to identify common leaf conditions and what to observe.",
                style = MaterialTheme.typography.bodyMedium,
                color = Color.White,
            )
        }
    }
}

@Composable
private fun ConditionCard(info: LeafConditionInfo, onClick: () -> Unit) {
    val condition = info.condition
    Card(
        onClick = onClick,
        modifier = Modifier
            .fillMaxWidth()
            .heightIn(min = 112.dp)
            .testTag("guide_${condition.key}"),
        shape = RoundedCornerShape(18.dp),
        colors = CardDefaults.cardColors(containerColor = LeafSurface),
        elevation = CardDefaults.cardElevation(defaultElevation = 1.dp),
        border = androidx.compose.foundation.BorderStroke(1.dp, LeafDivider.copy(alpha = 0.65f)),
    ) {
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .padding(10.dp),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            Image(
                painter = painterResource(condition.thumbnailImage),
                contentDescription = "Illustrative field photograph for ${condition.label}",
                contentScale = ContentScale.Crop,
                alignment = if (condition == LeafCondition.Healthy) Alignment.CenterEnd else Alignment.Center,
                modifier = Modifier
                    .width(98.dp)
                    .height(92.dp)
                    .clip(RoundedCornerShape(14.dp)),
            )
            Spacer(Modifier.width(12.dp))
            Column(modifier = Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(4.dp)) {
                Text(
                    condition.label,
                    style = MaterialTheme.typography.titleMedium,
                    color = LeafForest,
                    fontWeight = FontWeight.SemiBold,
                )
                Text(info.summary, style = MaterialTheme.typography.bodySmall, color = LeafBody)
            }
            Spacer(Modifier.width(4.dp))
            Surface(color = LeafPaleSage, shape = CircleShape, modifier = Modifier.size(32.dp)) {
                Box(contentAlignment = Alignment.Center) {
                    Image(
                        painter = painterResource(condition.markerImage),
                        contentDescription = null,
                        modifier = Modifier.size(20.dp),
                    )
                }
            }
            Icon(
                Icons.AutoMirrored.Filled.KeyboardArrowRight,
                contentDescription = null,
                tint = LeafForest,
                modifier = Modifier
                    .size(28.dp)
                    .semantics { contentDescription = "Open ${condition.label}" },
            )
        }
    }
}
